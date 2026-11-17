# -*- coding: utf-8 -*-
"""Append-only authority history on disk. A shorter file is not a new head."""
from __future__ import annotations

import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog


class AuthorityLedger:
    def __init__(self, path: Path, log: AuthorityLog) -> None:
        self.path = Path(path)
        self.log = log

    def save(self, *, crash: str | None = None) -> None:
        if crash == "before_ledger":
            raise IsolatedMigrationError("ledger_not_written", committed=False)
        raw = self.log.export_history()
        temporary = self.path.with_suffix(".tmp")
        if crash == "during_ledger":
            temporary.write_bytes(b"{")
            temporary.replace(self.path)
            raise IsolatedMigrationError("ledger_torn", committed=False)
        try:
            temporary.write_bytes(raw)
            # os.replace returning is not proof the new bytes survive power loss.
            temporary.replace(self.path)
        except OSError as exc:
            raise IsolatedMigrationError("ledger_not_written", committed=False) from exc
        if crash == "after_ledger":
            raise IsolatedMigrationError("ledger_committed_pin_pending", committed=True)

    @classmethod
    def load(cls, path: Path, key: Ed25519PrivateKey, trust_domain_id: str) -> "AuthorityLedger":
        try:
            raw = Path(path).read_bytes()
        except OSError as exc:
            raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False) from exc
        try:
            verified = AuthorityLog.verify_history(raw, key.public_key())
            payload = json.loads(raw.decode("utf-8"))
        except (IsolatedMigrationError, UnicodeError, json.JSONDecodeError) as exc:
            raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False) from exc
        if payload.get("trust_domain_id") != trust_domain_id or verified["head"] is None:
            raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False)
        log = AuthorityLog(trust_domain_id, key)
        log.entries = payload["entries"]
        return cls(path, log)

    def head(self) -> dict:
        head = self.log.head()
        if head is None:
            raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False)
        return head
