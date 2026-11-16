# -*- coding: utf-8 -*-
"""TrustWitnessProtocol v1. A same-host store is not a production boundary.

The witness signs its head. A client pins the witness public key. Rolling the
local registry back does not make an old head current. Restoring the witness
store itself is a separate failure and is not treated as solved.
"""
from __future__ import annotations

import base64
import hashlib
import json
import threading
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

PROTOCOL = "TrustWitnessProtocol.v1"
_ZERO = "0" * 64


def canonical(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_of(document: dict) -> str:
    return hashlib.sha256(canonical(document)).hexdigest()


def _public_bytes(key: Ed25519PrivateKey | Ed25519PublicKey) -> bytes:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    public = key.public_key() if isinstance(key, Ed25519PrivateKey) else key
    return public.public_bytes(Encoding.Raw, PublicFormat.Raw)


def fingerprint(key: Ed25519PrivateKey | Ed25519PublicKey) -> str:
    return hashlib.sha256(_public_bytes(key)).hexdigest()


def _sign(key: Ed25519PrivateKey, payload: bytes) -> str:
    return base64.b64encode(key.sign(payload)).decode("ascii")


def _verify(public: Ed25519PublicKey, payload: bytes, signature: str) -> bool:
    try:
        public.verify(base64.b64decode(signature, validate=True), payload)
    except Exception:
        return False
    return True


def _refuse_domain(domain: str) -> None:
    if domain == "mnemosyne_037_production":
        raise IsolatedMigrationError("production_witness_not_opened", committed=False)


def revocation_digest(fingerprints: list[str]) -> str:
    ordered = sorted(set(fingerprints))
    return hashlib.sha256(canonical({"revocations": ordered})).hexdigest()


def state_body(
    *,
    witness_id: str,
    trust_domain_id: str,
    registry_revision: int,
    generation: int,
    registry_digest: str,
    revocations: list[str],
    previous_state_digest: str,
    issued_at: str,
    witness_key_id: str,
) -> dict:
    ordered = sorted(set(revocations))
    body = {
        "protocol": PROTOCOL,
        "witness_id": witness_id,
        "trust_domain_id": trust_domain_id,
        "registry_revision": int(registry_revision),
        "generation": int(generation),
        "registry_digest": registry_digest,
        "revocations": ordered,
        "revocation_digest": revocation_digest(ordered),
        "revocation_sequence": len(ordered),
        "previous_state_digest": previous_state_digest,
        "issued_at": issued_at,
        "witness_key_id": witness_key_id,
    }
    if body["revocation_digest"] != revocation_digest(ordered):
        raise IsolatedMigrationError("witness_rejected", committed=False)
    return body


def sign_state(key: Ed25519PrivateKey, body: dict, challenge: str) -> dict:
    state_digest = digest_of(body)
    signed = {
        "challenge": challenge,
        "state_digest": state_digest,
        "witness_key_id": body["witness_key_id"],
        "protocol": PROTOCOL,
    }
    return {
        "state": {**body, "state_digest": state_digest},
        "challenge": challenge,
        "witness_signature": _sign(key, canonical(signed)),
    }


class WitnessNode:
    """Isolated prototype. production_boundary is always false."""

    production_boundary = False

    def __init__(self, witness_id: str, trust_domain_id: str, witness_key: Ed25519PrivateKey, publisher: Ed25519PublicKey) -> None:
        _refuse_domain(trust_domain_id)
        self.witness_id = witness_id
        self.trust_domain_id = trust_domain_id
        self._key = witness_key
        self._keys = {fingerprint(witness_key): witness_key}
        self.witness_key_id = fingerprint(witness_key)
        self.publisher_fingerprint = fingerprint(publisher)
        self._publisher = publisher
        self._lock = threading.Lock()
        self.reachable = True
        self.lose_response = False
        self.head: dict | None = None
        self._requests: dict[str, str] = {}
        self._results: dict[str, str] = {}
        self._path: Path | None = None

    def public_material(self) -> dict:
        return {
            "witness_key_id": self.witness_key_id,
            "witness_public": base64.b64encode(_public_bytes(self._key)).decode("ascii"),
            "publisher_fingerprint": self.publisher_fingerprint,
            "production_boundary": False,
        }

    def generation(self) -> int:
        if self.head is None:
            return 0
        return int(self.head["generation"])

    def _require_open(self) -> None:
        if not self.reachable:
            raise IsolatedMigrationError("witness_unavailable", committed=False)

    def _response(self, challenge: str) -> dict:
        if self.head is None:
            raise IsolatedMigrationError("witness_unavailable", committed=False)
        key = self._keys[self.head["witness_key_id"]]
        body = {key: value for key, value in self.head.items() if key != "state_digest"}
        return sign_state(key, body, challenge)

    def read(self, challenge: str) -> dict:
        self._require_open()
        with self._lock:
            return self._response(challenge)

    def commit(self, request: dict, signature: str, challenge: str) -> dict:
        self._require_open()
        _refuse_domain(str(request.get("trust_domain_id", "")))
        body_digest = digest_of(request)
        if not _verify(self._publisher, canonical(request), signature):
            raise IsolatedMigrationError("witness_rejected", committed=False)
        if request.get("protocol") != PROTOCOL or request.get("witness_id") != self.witness_id:
            raise IsolatedMigrationError("witness_rejected", committed=False)
        if request.get("trust_domain_id") != self.trust_domain_id:
            raise IsolatedMigrationError("witness_rejected", committed=False)
        with self._lock:
            request_id = str(request["request_id"])
            if request_id in self._requests:
                if self._requests[request_id] != body_digest or self.head is None or self.head["state_digest"] != self._results[request_id]:
                    raise IsolatedMigrationError("witness_conflict", committed=False)
                return self._response(challenge)
            expected = request["expected_state_digest"]
            current = self.head["state_digest"] if self.head else _ZERO
            if expected != current:
                raise IsolatedMigrationError("witness_conflict", committed=False)
            revocations = sorted(set(request["revocations"]))
            if revocation_digest(revocations) != request["revocation_digest"] or len(revocations) != int(request["revocation_sequence"]):
                raise IsolatedMigrationError("witness_rejected", committed=False)
            if self.head is not None:
                if int(request["generation"]) < int(self.head["generation"]) or int(request["registry_revision"]) < int(self.head["registry_revision"]):
                    raise IsolatedMigrationError("witness_rejected", committed=False)
                if not set(self.head["revocations"]).issubset(revocations):
                    raise IsolatedMigrationError("witness_rejected", committed=False)
                if request["previous_state_digest"] != self.head["state_digest"]:
                    raise IsolatedMigrationError("witness_rejected", committed=False)
            elif request["previous_state_digest"] != _ZERO:
                raise IsolatedMigrationError("witness_rejected", committed=False)
            body = state_body(
                witness_id=self.witness_id,
                trust_domain_id=self.trust_domain_id,
                registry_revision=int(request["registry_revision"]),
                generation=int(request["generation"]),
                registry_digest=str(request["registry_digest"]),
                revocations=revocations,
                previous_state_digest=str(request["previous_state_digest"]),
                issued_at=str(request["issued_at"]),
                witness_key_id=self.witness_key_id,
            )
            signed = sign_state(self._key, body, challenge)
            self.head = signed["state"]
            self._requests[request_id] = body_digest
            self._results[request_id] = self.head["state_digest"]
            self._persist()
            if self.lose_response:
                raise IsolatedMigrationError("witness_commit_unknown", committed=True)
            return signed

    def rotate_witness_key(self, new_key: Ed25519PrivateKey, issued_at: str) -> dict:
        self._require_open()
        with self._lock:
            record = {
                "protocol": PROTOCOL,
                "new_key_id": fingerprint(new_key),
                "new_public": base64.b64encode(_public_bytes(new_key)).decode("ascii"),
                "previous_key_id": self.witness_key_id,
                "issued_at": issued_at,
            }
            signature = _sign(self._key, canonical(record))
            self._keys[fingerprint(new_key)] = new_key
            self._key = new_key
            self.witness_key_id = fingerprint(new_key)
            return {"record": record, "signature": signature}

    def save(self, path: Path) -> None:
        self._path = Path(path)
        self._persist()

    def _persist(self) -> None:
        if self._path is None:
            return
        payload = {
            "head": self.head,
            "requests": self._requests,
            "results": self._results,
            "witness_public": base64.b64encode(_public_bytes(self._key)).decode("ascii"),
            "witness_key_id": self.witness_key_id,
            "publisher_fingerprint": self.publisher_fingerprint,
        }
        self._path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")

    def load_public_head(self, path: Path) -> None:
        """Replace the stored head from a file. The signer keys stay in memory."""
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if "private" in json.dumps(payload):
            raise IsolatedMigrationError("witness_rejected", committed=False)
        self.head = payload["head"]
        self._requests = payload["requests"]
        self._results = payload["results"]


def sign_publisher(key: Ed25519PrivateKey, request: dict) -> str:
    return _sign(key, canonical(request))


def publisher_request(node: WitnessNode, *, request_id: str, generation: int, revision: int, registry_digest: str, revocations: list[str], issued_at: str) -> dict:
    current = node.head["state_digest"] if node.head else _ZERO
    ordered = sorted(set(revocations))
    return {
        "protocol": PROTOCOL,
        "witness_id": node.witness_id,
        "trust_domain_id": node.trust_domain_id,
        "request_id": request_id,
        "expected_state_digest": current,
        "previous_state_digest": current,
        "registry_revision": int(revision),
        "generation": int(generation),
        "registry_digest": registry_digest,
        "revocations": ordered,
        "revocation_digest": revocation_digest(ordered),
        "revocation_sequence": len(ordered),
        "issued_at": issued_at,
    }


class WitnessAdmission:
    """Compare local observations with a witness response. Never a production grant."""

    production_rollback_guarantee = False

    def __init__(self, pinned_keys: dict[str, Ed25519PublicKey]) -> None:
        self.pinned_keys = dict(pinned_keys)

    def accept_rotation(self, rotation: dict) -> None:
        record = rotation["record"]
        previous = self.pinned_keys.get(record["previous_key_id"])
        if previous is None or not _verify(previous, canonical(record), rotation["signature"]):
            raise IsolatedMigrationError("witness_rejected", committed=False)
        raw = base64.b64decode(record["new_public"], validate=True)
        if fingerprint(Ed25519PublicKey.from_public_bytes(raw)) != record["new_key_id"]:
            raise IsolatedMigrationError("witness_rejected", committed=False)
        self.pinned_keys[record["new_key_id"]] = Ed25519PublicKey.from_public_bytes(raw)

    def judge(self, local: dict, response: dict | None, *, challenge: str, failure: str | None = None) -> dict:
        base = {"production_rollback_guarantee": False, "high_risk_allowed": False}
        if failure == "witness_unavailable":
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_unavailable"}
        if failure == "witness_commit_unknown":
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_commit_unknown"}
        if response is None:
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_unavailable"}
        state = response["state"]
        key = self.pinned_keys.get(state["witness_key_id"])
        signed = {
            "challenge": response["challenge"],
            "state_digest": state["state_digest"],
            "witness_key_id": state["witness_key_id"],
            "protocol": PROTOCOL,
        }
        if key is None or response["challenge"] != challenge or not _verify(key, canonical(signed), response["witness_signature"]):
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_rejected"}
        if digest_of({item: state[item] for item in state if item != "state_digest"}) != state["state_digest"]:
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_rejected"}
        local_revocations = sorted(set(local["revocations"]))
        if int(local["generation"]) < int(state["generation"]) or not set(local_revocations).issuperset(state["revocations"]):
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "local_behind"}
        if int(local["generation"]) > int(state["generation"]) or set(local_revocations) != set(state["revocations"]):
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "local_ahead"}
        if local["registry_digest"] != state["registry_digest"] or int(local["registry_revision"]) != int(state["registry_revision"]):
            return {**base, "status": "RECONCILE_REQUIRED", "reason": "witness_conflict"}
        return {**base, "status": "matched", "reason": "witness_agrees", "high_risk_allowed": True}
