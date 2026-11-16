# -*- coding: utf-8 -*-
"""Audit trail. It records events and does not decide trust."""
from __future__ import annotations

from pathlib import Path

from cognitive_memory.storage.audit_ledger import AuditLedger
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError


class AuditManager:
    def __init__(self, path: Path) -> None:
        self.ledger = AuditLedger(path)
        self.fail = False

    def record(self, *, actor: str, action: str, before: dict, after: dict, key_id: str, result: str, reason: str) -> None:
        if self.fail:
            raise IsolatedMigrationError("audit_failed", committed=False)
        self.ledger.add(action, {
            "actor": actor,
            "before": before,
            "after": after,
            "key_id": key_id,
            "result": result,
            "reason": reason,
        })
