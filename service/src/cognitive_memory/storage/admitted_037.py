# -*- coding: utf-8 -*-
"""Admitted 037 execution. Environment variables cannot open the live database."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from cognitive_memory.storage.isolated_037 import FORBIDDEN_IDS, IsolatedMigrationError
from cognitive_memory.storage.production_037 import (
    APPLY_OPERATION,
    ROLLBACK_OPERATION,
    TARGET,
    _execute_bound_037,
    verify_approval,
)
from cognitive_memory.storage.production_authorization import verify_operation_approval, verify_signature
from cognitive_memory.storage.production_change_review import (
    LIVE_PRODUCTION_MODE,
    PRODUCTION_EXECUTION_APPROVED,
)
from cognitive_memory.storage.production_guard import (
    LIVE_FILE_INDEX,
    LIVE_PATH,
    LIVE_SIZE,
    LIVE_VOLUME_SERIAL,
    ProductionMigrationForbidden,
    is_live_production,
)

PRODUCTION_TRUST_REGISTRY = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\trust\037-production-anchors.json"
)
REHEARSAL_PURPOSE = "mnemosyne_037_rehearsal"
PRODUCTION_PURPOSE = "mnemosyne_037_production"
APPLY_DIFF = {
    "add_index": "idx_events_recorded",
    "add_migration": TARGET,
    "forbid": list(FORBIDDEN_IDS),
}
ROLLBACK_DIFF = {
    "drop_index": "idx_events_recorded",
    "delete_migration": TARGET,
    "forbid": list(FORBIDDEN_IDS),
}


def _ignore_environment() -> None:
    """These names are visible and unused. They do not admit the live database."""
    _unused = (
        os.environ.get("MNEMOSYNE_PRODUCTION_MODE"),
        os.environ.get("MNEMOSYNE_ALLOW_LIVE"),
        os.environ.get("MNEMOSYNE_037_EXECUTE"),
        os.environ.get("MNEMOSYNE_SKIP_BACKUP"),
    )
    if _unused is None:
        raise ProductionMigrationForbidden("live_production_mode_closed")


def _anchors(path: Path) -> list[dict]:
    registry = Path(path)
    if not registry.is_file():
        raise IsolatedMigrationError("trust_anchor_missing", committed=False)
    try:
        loaded = json.loads(registry.read_text(encoding="utf-8"))
        anchors = loaded["anchors"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False) from exc
    if not isinstance(anchors, list):
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    return anchors


def _anchor_for(anchors: list[dict], fingerprint: str, role: str, purpose: str, now: datetime) -> dict:
    matches = [
        item for item in anchors
        if item.get("fingerprint") == fingerprint and item.get("role") == role
    ]
    if len(matches) != 1:
        raise IsolatedMigrationError("trust_anchor_not_admitted", committed=False)
    anchor = matches[0]
    if anchor.get("source") == "cbcc" or str(anchor.get("purpose", "")).startswith("cbcc"):
        raise IsolatedMigrationError("cbcc_anchor_not_accepted_for_037", committed=False)
    if anchor.get("role") != role or anchor.get("purpose") != purpose:
        raise IsolatedMigrationError("trust_anchor_role_mismatch", committed=False)
    opening = datetime.strptime(anchor["not_before"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    closing = datetime.strptime(anchor["not_after"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if now < opening or now >= closing:
        raise IsolatedMigrationError("trust_anchor_expired", committed=False)
    return anchor


def _expected_diff(operation: str) -> dict:
    if operation == APPLY_OPERATION:
        return APPLY_DIFF
    if operation == ROLLBACK_OPERATION:
        return ROLLBACK_DIFF
    raise IsolatedMigrationError("operation_not_permitted", committed=False)


def execute_admitted_037(
    db_path: Path,
    permit: dict,
    execution_approval: dict,
    operation_approval: dict,
    *,
    trust_path: Path,
    observed_commit: str,
    audit_path: Path,
    ledger_path: Path,
    now: datetime | None = None,
    before_open=None,
    prepare_locked=None,
    after_claim=None,
    after_commit=None,
    restore_parent: Path | None = None,
    before_backup_recheck=None,
    after_restore_file=None,
) -> dict:
    """Apply or roll back 037 only after both signatures and the trust role match."""
    _ignore_environment()
    if LIVE_PRODUCTION_MODE != "closed" or PRODUCTION_EXECUTION_APPROVED:
        raise ProductionMigrationForbidden("live_production_mode_closed")
    moment = now or datetime.now(timezone.utc)
    digest = verify_signature(permit, execution_approval, now=moment)
    verify_approval(permit, execution_approval, observed_commit=observed_commit, now=moment)
    body = verify_operation_approval(operation_approval, now=moment)
    if body.get("permit_id") != permit["permit_id"] or body.get("permit_sha256") != digest:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    if body.get("git_commit") != observed_commit or body.get("operation") != permit["operation"]:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    if body.get("expected_diff") != _expected_diff(permit["operation"]):
        raise IsolatedMigrationError("expected_diff_mismatch", committed=False)
    if body.get("maintenance_window") != permit["maintenance_window"]:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    if body.get("backup_sha256") != permit["backup_sha256"] or body.get("backup_digest") != permit["backup_digest"]:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    if body.get("backup_identity") != permit["backup_identity"]:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    bound_identity = body.get("target_identity") or {}
    for key in ("volume_serial", "file_index", "size", "sha256"):
        if bound_identity.get(key) != permit["target_identity"].get(key):
            raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    if body.get("migrations") != permit["migrations"]:
        raise IsolatedMigrationError("schema_snapshot_mismatch", committed=False)
    target = Path(db_path)
    if Path(body["target_path"]).resolve() != target.resolve():
        raise IsolatedMigrationError("target_path_mismatch", committed=False)
    live = is_live_production(target)
    purpose = PRODUCTION_PURPOSE if live else REHEARSAL_PURPOSE
    registry = Path(trust_path)
    if live and registry.resolve() != PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_trust_path_required", committed=False)
    if not live and registry.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("rehearsal_cannot_use_production_registry", committed=False)
    anchors = _anchors(registry)
    approver = _anchor_for(anchors, operation_approval["fingerprint"], "operation_approver", purpose, moment)
    executor = _anchor_for(anchors, execution_approval["fingerprint"], "execution_permit", purpose, moment)
    if approver["fingerprint"] == executor["fingerprint"]:
        raise IsolatedMigrationError("key_role_conflict", committed=False)
    if live:
        identity = permit["target_identity"]
        if (
            target.resolve() != LIVE_PATH.resolve()
            or str(identity["volume_serial"]).upper() != LIVE_VOLUME_SERIAL
            or int(identity["file_index"]) != int(LIVE_FILE_INDEX)
            or int(identity["size"]) != int(LIVE_SIZE)
        ):
            raise IsolatedMigrationError("live_identity_not_bound", committed=False)
    result = _execute_bound_037(
        target, permit, execution_approval, observed_commit=observed_commit, audit_path=audit_path,
        ledger_path=ledger_path, now=moment, before_open=before_open, prepare_locked=prepare_locked,
        after_claim=after_claim, after_commit=after_commit, restore_parent=restore_parent,
        before_backup_recheck=before_backup_recheck, after_restore_file=after_restore_file,
    )
    result["approval_id"] = body["approval_id"]
    result["trust_purpose"] = purpose
    return result
