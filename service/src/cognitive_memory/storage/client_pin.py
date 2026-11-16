# -*- coding: utf-8 -*-
"""Client pin. A matching old pin and an old history are not proof of freshness."""
from __future__ import annotations

import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog, fingerprint


class PinStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def read(self) -> dict | None:
        if not self.path.is_file():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def bind_first(self, public: Ed25519PublicKey, history: bytes, *, verified_at: str) -> dict:
        if self.read() is not None:
            raise IsolatedMigrationError("pin_already_bound", committed=False)
        verified = AuthorityLog.verify_history(history, public)
        head = verified["head"]
        if head is None or verified["authority_id"] != fingerprint(public):
            raise IsolatedMigrationError("authority_rejected", committed=False)
        pin = self._pin(head, verified_at)
        self._write(pin)
        return pin

    def observe(self, public: Ed25519PublicKey, history: bytes, *, verified_at: str, online: bool) -> dict:
        current = self.read()
        if current is None:
            raise IsolatedMigrationError("pin_missing", committed=False)
        verified = AuthorityLog.verify_history(history, public)
        head = verified["head"]
        if verified["authority_id"] != current["authority_id"] or fingerprint(public) != current["authority_id"]:
            raise IsolatedMigrationError("authority_replaced", committed=False)
        if int(head["authority_revision"]) < int(current["last_accepted_revision"]) or int(head["generation"]) < int(current["last_accepted_generation"]):
            raise IsolatedMigrationError("history_behind_pin", committed=False)
        if not set(current["revocations"]).issubset(set(head["revocations"])):
            raise IsolatedMigrationError("revocation_shrunk", committed=False)
        if head["state_digest"] == current["last_accepted_state_digest"]:
            return {**current, "advanced": False, "online": online}
        if not online:
            raise IsolatedMigrationError("offline_pin_not_authorization", committed=False)
        updated = self._pin(head, verified_at)
        self._write(updated)
        return {**updated, "advanced": True, "online": True}

    def _pin(self, head: dict, verified_at: str) -> dict:
        return {
            "trust_domain_id": head["trust_domain_id"],
            "authority_id": head["authority_id"],
            "last_accepted_revision": int(head["authority_revision"]),
            "last_accepted_generation": int(head["generation"]),
            "last_accepted_state_digest": head["state_digest"],
            "last_verified_checkpoint": head["state_digest"],
            "last_verified_at": verified_at,
            "revocations": list(head["revocations"]),
        }

    def _write(self, pin: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(pin, sort_keys=True), encoding="utf-8")
        temporary.replace(self.path)
