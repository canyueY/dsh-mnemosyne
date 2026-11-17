# -*- coding: utf-8 -*-
"""Crash after a 035/036 permit is claimed and before the database write."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.authorize_035_036 import sign_permit
from cognitive_memory.storage.production_035_036 import execute_authorized_035_036
from cognitive_memory.storage.production_guard import file_identity, sha256_file


def main() -> int:
    db = Path(os.environ["M035_DB"])
    backup = Path(os.environ["M035_BACKUP"])
    ident = file_identity(db)
    backup_ident = file_identity(backup)
    permit = {
        "permit_id": "crash",
        "operation": "APPLY_035_036",
        "git_commit": "b9fb89575b3b53082aa3359f7530a5b675e9f475",
        "executor_sha256": "a" * 64,
        "expires_at": "2026-11-30T00:00:00Z",
        "maintenance_window": {"not_before": "2026-11-01T00:00:00Z", "not_after": "2026-12-01T00:00:00Z"},
        "target_path": str(db.resolve()),
        "target_identity": {
            "volume_serial": ident["volume_serial"],
            "file_index": int(ident["file_index"]),
            "size": int(ident["size"]),
            "links": int(ident["links"]),
            "sha256": sha256_file(db),
        },
        "backup_path": str(backup.resolve()),
        "backup_sha256": sha256_file(backup),
        "backup_identity": {
            "volume_serial": backup_ident["volume_serial"],
            "file_index": int(backup_ident["file_index"]),
            "size": int(backup_ident["size"]),
        },
        "schema_expectation": {
            "required": ["033_scenario_membership_object_index", "034_tms_home_bank_grant_revision"],
            "absent": [
                "035_cross_bank_dependency",
                "036_execution_context_and_cursor",
                "037_events_recorded_index",
            ],
        },
        "approver_id": "person-approver",
        "executor_id": "person-executor",
        "migrations": ["035_cross_bank_dependency", "036_execution_context_and_cursor"],
    }
    approval = sign_permit(
        permit,
        Ed25519PrivateKey.generate(),
        authorized_at="2026-11-17T00:00:00Z",
        valid_from="2026-11-01T00:00:00Z",
        valid_until="2026-12-01T00:00:00Z",
    )

    def phase(name: str) -> None:
        if name == "after_claim":
            os._exit(91)

    execute_authorized_035_036(
        db,
        permit,
        approval,
        observed_commit=permit["git_commit"],
        observed_executor_sha256=permit["executor_sha256"],
        executor_id="person-executor",
        ledger_path=Path(os.environ["M035_LEDGER"]),
        audit_path=Path(os.environ["M035_AUDIT"]),
        now=datetime(2026, 11, 17, tzinfo=timezone.utc),
        phase=phase,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
