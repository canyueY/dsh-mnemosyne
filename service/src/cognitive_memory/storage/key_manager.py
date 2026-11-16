# -*- coding: utf-8 -*-
"""Development keys only. Roles cannot sign for each other."""
from __future__ import annotations

import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import fingerprint

ROLES = {"authority", "custody", "operational", "recovery"}


class KeyManager:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.index_path = self.directory / "index.json"
        self._keys: dict[str, Ed25519PrivateKey] = {}

    def create(self, role: str) -> str:
        if role not in ROLES:
            raise IsolatedMigrationError("key_role_rejected", committed=False)
        current = self.public_record("authority") if role == "authority" else None
        if current is not None and not current["revoked"]:
            raise IsolatedMigrationError("authority_key_exists", committed=False)
        key = Ed25519PrivateKey.generate()
        key_id = fingerprint(key)
        record = {"role": role, "purpose": "development", "fingerprint": key_id, "revoked": False}
        (self.directory / f"{role}.key").write_bytes(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        (self.directory / f"{role}.pub").write_bytes(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
        index = self._index()
        index.append(record)
        self._write_index(index)
        self._keys[role] = key
        return key_id

    def load(self, role: str) -> Ed25519PrivateKey:
        record = self.public_record(role)
        if record is None or record["revoked"]:
            raise IsolatedMigrationError("key_unavailable", committed=False)
        if record["purpose"] != "development":
            raise IsolatedMigrationError("production_key_not_created", committed=False)
        raw = (self.directory / f"{role}.key").read_bytes()
        key = Ed25519PrivateKey.from_private_bytes(raw)
        if fingerprint(key) != record["fingerprint"]:
            raise IsolatedMigrationError("key_fingerprint_mismatch", committed=False)
        self._keys[role] = key
        return key

    def public_record(self, role: str) -> dict | None:
        matches = [item for item in self._index() if item["role"] == role]
        return matches[-1] if matches else None

    def revoke(self, role: str) -> None:
        index = self._index()
        found = False
        for item in index:
            if item["role"] == role and not item["revoked"]:
                item["revoked"] = True
                found = True
        if not found:
            raise IsolatedMigrationError("key_unavailable", committed=False)
        self._write_index(index)

    def _index(self) -> list[dict]:
        if not self.index_path.is_file():
            return []
        return json.loads(self.index_path.read_text(encoding="utf-8"))

    def _write_index(self, index: list[dict]) -> None:
        self.index_path.write_text(json.dumps(index, sort_keys=True), encoding="utf-8")
