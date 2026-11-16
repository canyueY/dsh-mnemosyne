# -*- coding: utf-8 -*-
"""Recovery does not copy an old file back into the current head."""
from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_authority_protocol import fingerprint


def recover_authority(*, material: str | None, successor: Ed25519PrivateKey | None, lost_authority_id: str) -> dict:
    if material != "offline-recovery-present" or successor is None:
        raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False)
    successor_id = fingerprint(successor)
    if successor_id == lost_authority_id:
        raise IsolatedMigrationError("RECOVERY_REQUIRED", committed=False)
    return {
        "status": "successor_recorded",
        "successor_id": successor_id,
        "revoked_authority_id": lost_authority_id,
        "high_risk_allowed": False,
    }


def refuse_revoked_node(checkpoint: dict, node_id: str) -> None:
    if node_id in set(checkpoint.get("revocations", [])):
        raise IsolatedMigrationError("revoked_node_rejected", committed=False)
