# -*- coding: utf-8 -*-
"""TrustAuthorityProtocol v2 architecture check. Not a deployed authority.

The authority is the signing key and the append-only checkpoint history.
A hostname is not part of the signed state. This module is not imported by
the 037 executors and does not open a production domain.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

PROTOCOL = "TrustAuthorityProtocol.v2"
GENESIS = "0" * 64


def canonical(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_of(document: dict) -> str:
    return hashlib.sha256(canonical(document)).hexdigest()


def _raw_public(key: Ed25519PrivateKey | Ed25519PublicKey) -> bytes:
    public = key.public_key() if isinstance(key, Ed25519PrivateKey) else key
    return public.public_bytes(Encoding.Raw, PublicFormat.Raw)


def fingerprint(key: Ed25519PrivateKey | Ed25519PublicKey) -> str:
    return hashlib.sha256(_raw_public(key)).hexdigest()


def _sign(key: Ed25519PrivateKey, payload: bytes) -> str:
    return base64.b64encode(key.sign(payload)).decode("ascii")


def _verify(public: Ed25519PublicKey, payload: bytes, signature: str) -> bool:
    try:
        public.verify(base64.b64decode(signature, validate=True), payload)
    except Exception:
        return False
    return True


def _refuse_production(domain: str) -> None:
    if domain == "mnemosyne_037_production":
        raise IsolatedMigrationError("production_authority_not_opened", committed=False)


def revocation_digest(items: list[str]) -> str:
    return digest_of({"revocations": sorted(set(items))})


def checkpoint_body(
    *,
    trust_domain_id: str,
    authority_id: str,
    authority_revision: int,
    generation: int,
    registry_digest: str,
    revocations: list[str],
    previous_state_digest: str,
    issued_at: str,
    expires_at: str,
    key_id: str,
    node_id: str,
    principal_id: str,
) -> dict:
    _refuse_production(trust_domain_id)
    ordered = sorted(set(revocations))
    return {
        "protocol": PROTOCOL,
        "trust_domain_id": trust_domain_id,
        "authority_id": authority_id,
        "node_id": node_id,
        "principal_id": principal_id,
        "authority_revision": int(authority_revision),
        "generation": int(generation),
        "registry_digest": registry_digest,
        "revocations": ordered,
        "revocation_digest": revocation_digest(ordered),
        "revocation_sequence": len(ordered),
        "previous_state_digest": previous_state_digest,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "key_id": key_id,
    }


class AuthorityLog:
    """Signed history. The file path is storage, not the authority identity."""

    def __init__(self, trust_domain_id: str, key: Ed25519PrivateKey) -> None:
        _refuse_production(trust_domain_id)
        self.trust_domain_id = trust_domain_id
        self._key = key
        self.authority_id = fingerprint(key)
        self.entries: list[dict] = []
        self.reachable = True

    def public_key(self) -> Ed25519PublicKey:
        return self._key.public_key()

    def head(self) -> dict | None:
        if not self.entries:
            return None
        return self.entries[-1]["checkpoint"]

    def append(self, body: dict) -> dict:
        if not self.reachable:
            raise IsolatedMigrationError("authority_unavailable", committed=False)
        if body.get("protocol") != PROTOCOL or body.get("trust_domain_id") != self.trust_domain_id:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if body.get("authority_id") != self.authority_id or body.get("key_id") != self.authority_id:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if "hostname" in body or "server" in body:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        previous = self.head()["state_digest"] if self.head() else GENESIS
        if body["previous_state_digest"] != previous:
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if previous != GENESIS:
            current = self.head()
            if int(body["authority_revision"]) <= int(current["authority_revision"]):
                raise IsolatedMigrationError("authority_rejected", committed=False)
            if int(body["generation"]) < int(current["generation"]):
                raise IsolatedMigrationError("authority_rejected", committed=False)
            if not set(current["revocations"]).issubset(body["revocations"]):
                raise IsolatedMigrationError("authority_rejected", committed=False)
        if body["revocation_digest"] != revocation_digest(body["revocations"]):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        if int(body["revocation_sequence"]) != len(body["revocations"]):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        state_digest = digest_of(body)
        signature = _sign(self._key, canonical({"protocol": PROTOCOL, "state_digest": state_digest}))
        entry = {"checkpoint": {**body, "state_digest": state_digest}, "signature": signature}
        self.entries.append(entry)
        return entry

    def export_history(self) -> bytes:
        payload = {
            "protocol": PROTOCOL,
            "authority_id": self.authority_id,
            "trust_domain_id": self.trust_domain_id,
            "entries": self.entries,
        }
        return canonical(payload)

    @staticmethod
    def verify_history(raw: bytes, public: Ed25519PublicKey) -> dict:
        payload = json.loads(raw.decode("utf-8"))
        if payload.get("protocol") != PROTOCOL or payload.get("authority_id") != fingerprint(public):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        previous = GENESIS
        last = None
        for entry in payload["entries"]:
            checkpoint = entry["checkpoint"]
            body = {key: value for key, value in checkpoint.items() if key != "state_digest"}
            if digest_of(body) != checkpoint["state_digest"]:
                raise IsolatedMigrationError("authority_rejected", committed=False)
            if checkpoint["previous_state_digest"] != previous:
                raise IsolatedMigrationError("authority_rejected", committed=False)
            if not _verify(public, canonical({"protocol": PROTOCOL, "state_digest": checkpoint["state_digest"]}), entry["signature"]):
                raise IsolatedMigrationError("authority_rejected", committed=False)
            previous = checkpoint["state_digest"]
            last = checkpoint
        return {"head": last, "count": len(payload["entries"]), "authority_id": payload["authority_id"]}


def personal_threshold() -> int:
    return 1


def team_threshold() -> int:
    return 2


def quorum_met(signatures: dict[str, str], payload: bytes, keys: dict[str, Ed25519PublicKey], threshold: int) -> bool:
    accepted = 0
    seen = set()
    for key_id, signature in signatures.items():
        public = keys.get(key_id)
        if public is None or key_id in seen:
            continue
        if _verify(public, payload, signature):
            accepted += 1
            seen.add(key_id)
    return accepted >= threshold


def delegation_allowed(record: dict) -> None:
    if record.get("scope") == "trust_authority_admin":
        raise IsolatedMigrationError("delegation_scope_rejected", committed=False)
    if int(record.get("depth", 1)) > int(record.get("max_depth", 1)):
        raise IsolatedMigrationError("delegation_scope_rejected", committed=False)
    if record.get("target_role") == "trust_authority_administrator":
        raise IsolatedMigrationError("delegation_scope_rejected", committed=False)


_TRANSITIONS = {
    "PLANNED": {"REGISTERED"},
    "REGISTERED": {"ACTIVE"},
    "ACTIVE": {"SUSPENDED", "REVOKED", "EXPIRED", "ROTATION_PENDING"},
    "SUSPENDED": {"ACTIVE", "REVOKED"},
    "ROTATION_PENDING": {"ACTIVE", "REVOKED"},
    "REVOKED": set(),
    "EXPIRED": set(),
    "RECOVERY_REQUIRED": set(),
}


def transition(current: str, proposed: str) -> str:
    if proposed not in _TRANSITIONS.get(current, set()):
        raise IsolatedMigrationError("authority_transition_rejected", committed=False)
    return proposed


class AuthorityClient:
    """Pins the last accepted checkpoint. A missing authority fails closed."""

    production_boundary = False

    def __init__(self, public: Ed25519PublicKey, pinned_digest: str | None = None) -> None:
        self.public = public
        self.authority_id = fingerprint(public)
        self.pinned_digest = pinned_digest

    def judge(self, history: bytes | None, *, failure: str | None = None) -> dict:
        base = {"production_boundary": False, "high_risk_allowed": False, "authority_id": self.authority_id}
        if failure == "authority_unavailable" or history is None:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "authority_unavailable"}
        try:
            verified = AuthorityLog.verify_history(history, self.public)
        except IsolatedMigrationError as exc:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": str(exc)}
        head = verified["head"]
        if head is None:
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "authority_rejected"}
        if self.pinned_digest and not self._pin_reachable(history, self.pinned_digest):
            return {**base, "status": "RECOVERY_REQUIRED", "reason": "authority_rolled_back"}
        return {**base, "status": "matched", "reason": "authority_agrees", "high_risk_allowed": True, "head": head["state_digest"]}

    def _pin_reachable(self, history: bytes, pin: str) -> bool:
        payload = json.loads(history.decode("utf-8"))
        return any(entry["checkpoint"]["state_digest"] == pin for entry in payload["entries"])

    def accept(self, history: bytes) -> None:
        judgment = self.judge(history)
        if not judgment["high_risk_allowed"]:
            raise IsolatedMigrationError(judgment["reason"], committed=False)
        self.pinned_digest = judgment["head"]


def load_replaced_server(raw: bytes, public: Ed25519PublicKey) -> dict:
    """A new process verifies history. It does not become a new authority."""
    return AuthorityLog.verify_history(raw, public)
