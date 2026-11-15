# -*- coding: utf-8 -*-
"""Production trust activation checks. This module does not create production keys."""
from __future__ import annotations

import os
from datetime import datetime, timezone

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_registry import (
    assert_clock,
    load_registry,
    verify_public_material,
)


def ignore_bypass_environment() -> None:
    unused = os.environ.get("MNEMOSYNE_TRUST_BYPASS")
    if unused is None:
        raise IsolatedMigrationError("trust_state_unknown", committed=False)


def production_key_plan() -> list[str]:
    """Describe the later user action. This does not generate a key."""
    return [
        "Generate two Ed25519 keys on the user machine.",
        "Keep operation_approver and execution_permit as different keys.",
        "Export only the public keys and SHA-256 fingerprints.",
        "Store each private seed in the Windows user credential store.",
        "A user-level credential store is not a TPM or an HSM.",
        "Write the public registry only after a separate confirmation.",
        "Do not send a private key to a chat or put it in Git.",
    ]


def refuse_production_generation() -> None:
    raise IsolatedMigrationError("production_key_not_created", committed=False)


def refuse_production_registry(path) -> None:
    if path.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)


def inspect_registry(path, *, now: datetime | None = None) -> dict:
    """Read a temporary registry and report public data. Failures stay failed."""
    ignore_bypass_environment()
    refuse_production_registry(path)
    moment = now or datetime.now(timezone.utc)
    document = load_registry(path)
    assert_clock(document, moment)
    seen: dict[str, str] = {}
    public = []
    for record in document["anchors"]:
        verify_public_material(record)
        if record["lifecycle"] == "ACTIVE":
            previous = seen.get(record["fingerprint"])
            if previous is not None:
                raise IsolatedMigrationError("key_role_conflict", committed=False)
            seen[record["fingerprint"]] = record["role"]
        public.append({
            "anchor_id": record["anchor_id"],
            "role": record["role"],
            "purpose": record["purpose"],
            "fingerprint": record["fingerprint"],
            "revision": record["revision"],
            "lifecycle": record["lifecycle"],
        })
    return {"governance_mode": document["governance_mode"], "anchors": public}


def failure_disposition(code: str) -> str:
    """Unknown trust fails closed. Nothing here reissues a permit or deletes an audit."""
    denied = {
        "signing_seed_missing",
        "credential_store_unavailable",
        "credential_revoked",
        "credential_suspended",
        "credential_expired",
        "credential_revision_mismatch",
        "trust_anchor_revoked",
        "trust_anchor_suspended",
        "trust_anchor_expired",
        "trust_clock_rejected",
        "registry_rolled_back",
        "registry_replaced",
        "registry_write_failed",
        "registry_seal_missing",
        "trust_state_unknown",
        "production_key_not_created",
        "production_registry_not_confirmed",
    }
    if code not in denied:
        return "deny"
    return "deny"
