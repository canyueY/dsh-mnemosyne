# -*- coding: utf-8 -*-
"""Authorized APPLY_035_036 and ROLLBACK_035_036.

The copy entry in migrate_035_036 keeps refusing the live file. This module is
the only 035/036 entry that can bind that file, and only after a separate
permit. It does not sign permits and does not accept a 037 permit.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from cognitive_memory.storage.authorize_035_036 import (
    APPLY_OPERATION,
    PERMIT_KEYS,
    ROLLBACK_OPERATION,
    AuthorizationError,
    verify_permit,
)
from cognitive_memory.storage.migrate_035_036 import (
    Migration035Error,
    execute_035_036,
    inspect_commit,
    restore_from_backup,
)
from cognitive_memory.storage.permit_ledger import PermitError, PermitLedger
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    file_identity,
    refuse_live_production,
    sha256_file,
)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _audit(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def _identity(path: Path) -> dict[str, Any]:
    ident = file_identity(path)
    return {
        "volume_serial": ident["volume_serial"],
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
        "links": int(ident["links"]),
        "sha256": sha256_file(path),
    }


def _backup_identity(path: Path) -> dict[str, Any]:
    ident = file_identity(path)
    return {
        "volume_serial": ident["volume_serial"],
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
    }


def _is_live_argument(path: Path) -> bool:
    candidate = Path(path)
    if candidate == LIVE_PATH:
        return True
    try:
        return candidate.resolve() == LIVE_PATH.resolve()
    except OSError:
        return False


def execute_authorized_035_036(
    db_path: Path,
    permit: dict[str, Any],
    approval: dict[str, Any],
    *,
    observed_commit: str,
    observed_executor_sha256: str,
    executor_id: str,
    ledger_path: Path,
    audit_path: Path,
    now: datetime | None = None,
    phase: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Apply or roll back 035/036. Authorization failures happen before a write connection."""
    target = Path(db_path)
    if _is_live_argument(target) and permit.get("target_path") != str(LIVE_PATH):
        _audit(audit_path, {"at": _now(), "code": "live_target_not_in_permit", "committed": False})
        raise AuthorizationError("live_target_not_in_permit")
    if not isinstance(permit, dict) or set(permit.keys()) != PERMIT_KEYS:
        _audit(audit_path, {"at": _now(), "code": "permit_shape", "committed": False})
        raise AuthorizationError("permit_shape")
    try:
        target_identity = _identity(target)
        backup = Path(permit["backup_path"])
        refuse_live_production(backup)
        digest = verify_permit(
            permit,
            approval,
            observed_commit=observed_commit,
            observed_executor_sha256=observed_executor_sha256,
            executor_id=executor_id,
            target_path=str(target.resolve()),
            target_identity=target_identity,
            backup_sha256=sha256_file(backup),
            backup_identity=_backup_identity(backup),
            now=now,
        )
    except AuthorizationError as exc:
        _audit(audit_path, {"at": _now(), "code": exc.code, "permit_id": permit.get("permit_id"), "committed": False})
        raise
    ledger = PermitLedger(ledger_path)
    try:
        ledger.approve(permit["permit_id"], digest, permit["operation"])
        ledger.claim(permit["permit_id"], digest)
    except PermitError as exc:
        _audit(audit_path, {"at": _now(), "code": str(exc), "permit_id": permit["permit_id"], "committed": False})
        raise AuthorizationError(str(exc)) from exc
    hook = phase or (lambda _name: None)
    hook("after_claim")
    try:
        again = _identity(target)
        if again != target_identity:
            ledger.transition(permit["permit_id"], "FAILED", expected={"EXECUTING"})
            raise AuthorizationError("identity_changed")
        if permit["operation"] == APPLY_OPERATION:
            result = execute_035_036(
                target,
                expected_sha256=target_identity["sha256"],
                source_label="authorized-035-036",
                phase=hook,
                backup_dir=None,
            )
        elif permit["operation"] == ROLLBACK_OPERATION:
            result = restore_from_backup(target, backup)
        else:
            raise AuthorizationError("operation_rejected")
    except Exception as exc:
        code = getattr(exc, "code", exc.__class__.__name__)
        try:
            ledger.transition(permit["permit_id"], "FAILED", expected={"EXECUTING"})
        except PermitError:
            pass
        _audit(audit_path, {"at": _now(), "code": code, "permit_id": permit["permit_id"], "committed": False})
        raise
    ledger.transition(permit["permit_id"], "COMMITTED", expected={"EXECUTING"})
    record = {"at": _now(), "code": "committed", "permit_id": permit["permit_id"], "operation": permit["operation"], "committed": True}
    _audit(audit_path, record)
    return result


def reconcile_unknown(db_path: Path, permit_id: str, ledger_path: Path) -> dict[str, Any]:
    """Read-only classification after a crash. Does not open a write connection."""
    seen = inspect_commit(db_path)
    ledger = PermitLedger(ledger_path)
    row = ledger.get(permit_id)
    state = None if row is None else row["state"]
    if state != "EXECUTING":
        return {"ok": False, "status": "not_executing", "ledger": state, "database": seen["status"]}
    if seen["status"] == "mixed":
        ledger.transition(permit_id, "COMMIT_UNKNOWN", expected={"EXECUTING"})
        return {"ok": False, "status": "mixed_stop", "rerun_allowed": False}
    if seen["status"] == "applied":
        ledger.transition(permit_id, "RECONCILED", expected={"EXECUTING"})
        return {"ok": True, "status": "applied", "rerun_allowed": False}
    ledger.transition(permit_id, "FAILED", expected={"EXECUTING"})
    return {"ok": False, "status": seen["status"], "rerun_allowed": False, "new_permit_required": True}
