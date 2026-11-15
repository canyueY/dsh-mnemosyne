# -*- coding: utf-8 -*-
"""Production entry for 037 only. Does not invoke the full migrator."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from cognitive_memory.storage.isolated_037 import (
    FORBIDDEN_IDS,
    INDEX_SQL,
    TARGET,
    IsolatedMigrationError,
    _durable,
    _inspect,
    _now,
    _precondition,
)
from cognitive_memory.storage.production_guard import (
    ProductionMigrationForbidden,
    file_identity,
    is_reparse_point,
    refuse_live_production,
    sha256_file,
)

APPLY_SQL = INDEX_SQL
ROLLBACK_SQL = "DROP INDEX idx_events_recorded"
PERMIT_KEYS = {
    "permit_id",
    "expires_at",
    "git_commit",
    "maintenance_window",
    "target_identity",
    "migrations",
    "indexes",
    "sql",
    "migration_id",
    "operation",
    "backup_sha256",
    "backup_path",
    "backup_recorded_at",
    "backup_digest",
    "backup_identity",
    "statement",
}
IDENTITY_KEYS = {
    "volume_serial", "file_index", "size", "links", "sha256", "wal_size", "wal_file_index",
}
APPLY_OPERATION = "APPLY_037"
ROLLBACK_OPERATION = "ROLLBACK_037"


def canonical_permit(permit: dict) -> bytes:
    return json.dumps(permit, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def permit_sha256(permit: dict) -> str:
    return hashlib.sha256(canonical_permit(permit)).hexdigest()


def _parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _identity_view(path: Path) -> dict:
    ident = file_identity(path)
    wal = Path(str(path) + "-wal")
    if wal.is_file():
        wal_ident = file_identity(wal)
        wal_size = int(wal_ident["size"])
        wal_index = int(wal_ident["file_index"])
    else:
        wal_size = 0
        wal_index = 0
    return {
        "volume_serial": ident["volume_serial"],
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
        "links": int(ident["links"]),
        "sha256": sha256_file(path),
        "wal_size": wal_size,
        "wal_file_index": wal_index,
    }


def sqlite_handle_identity(conn: sqlite3.Connection, expected_path: Path) -> dict:
    """File identity of the handle SQLite opened, not of a later path lookup."""
    import ctypes
    from ctypes import wintypes

    from cognitive_memory.storage.production_guard import identity_from_handle

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel.GetModuleHandleW.restype = wintypes.HMODULE
    kernel.GetProcAddress.argtypes = [wintypes.HMODULE, wintypes.LPCSTR]
    kernel.GetProcAddress.restype = ctypes.c_void_p
    module = kernel.GetModuleHandleW("sqlite3.dll")
    filename_addr = kernel.GetProcAddress(module, b"sqlite3_db_filename") if module else None
    control_addr = kernel.GetProcAddress(module, b"sqlite3_file_control") if module else None
    if not filename_addr or not control_addr:
        raise IsolatedMigrationError("connection_handle_unavailable", committed=False)
    filename_of = ctypes.CFUNCTYPE(ctypes.c_char_p, ctypes.c_void_p, ctypes.c_char_p)(filename_addr)
    control = ctypes.CFUNCTYPE(
        ctypes.c_int, ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p
    )(control_addr)
    obj = ctypes.c_void_p.from_buffer(ctypes.py_object(conn)).value
    database = ctypes.c_void_p.from_address(obj + 16).value
    raw_name = filename_of(ctypes.c_void_p(database), b"main")
    if not raw_name:
        raise IsolatedMigrationError("connection_file_mismatch", committed=False)
    opened = Path(os_fsdecode(raw_name)).resolve()
    if opened != expected_path.resolve():
        raise IsolatedMigrationError("connection_file_mismatch", committed=False)
    handle = ctypes.c_void_p()
    rc = control(ctypes.c_void_p(database), b"main", 29, ctypes.byref(handle))
    if rc != 0 or not handle.value:
        raise IsolatedMigrationError("connection_handle_unavailable", committed=False)
    return identity_from_handle(int(handle.value))


def os_fsdecode(raw: bytes) -> str:
    return raw.decode("utf-8", "surrogateescape")


def _same_identity(left: dict, right: dict) -> bool:
    return all(left[key] == right[key] for key in IDENTITY_KEYS)


def verify_approval(permit: dict, approval: dict, *, observed_commit: str, now: datetime | None = None) -> str:
    """Confirm the permit is approved. This does not mean the migration ran."""
    if set(permit.keys()) != PERMIT_KEYS:
        raise IsolatedMigrationError("permit_shape", committed=False)
    if "executed" in approval or "execution_status" in approval:
        raise IsolatedMigrationError("approval_must_not_claim_execution", committed=False)
    if approval.get("permit_id") != permit["permit_id"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    digest = permit_sha256(permit)
    if permit["git_commit"] != observed_commit:
        raise IsolatedMigrationError("git_commit_mismatch", committed=False)
    if permit["migration_id"] != TARGET:
        raise IsolatedMigrationError("migration_id_not_permitted", committed=False)
    if permit["operation"] not in {APPLY_OPERATION, ROLLBACK_OPERATION}:
        raise IsolatedMigrationError("operation_not_permitted", committed=False)
    expected_sql = APPLY_SQL if permit["operation"] == APPLY_OPERATION else ROLLBACK_SQL
    if permit["sql"] != expected_sql:
        raise IsolatedMigrationError("sql_not_permitted", committed=False)
    moment = now or datetime.now(timezone.utc)
    if moment >= _parse_time(permit["expires_at"]):
        raise IsolatedMigrationError("permit_expired", committed=False)
    window = permit["maintenance_window"]
    if moment < _parse_time(window["not_before"]) or moment >= _parse_time(window["not_after"]):
        raise IsolatedMigrationError("outside_maintenance_window", committed=False)
    recorded = _parse_time(permit["backup_recorded_at"])
    if recorded > moment:
        raise IsolatedMigrationError("backup_recorded_at_invalid", committed=False)
    identity = permit["backup_identity"]
    if set(identity) != {"volume_serial", "file_index", "size"}:
        raise IsolatedMigrationError("permit_shape", committed=False)
    if not isinstance(permit["backup_digest"], str) or len(permit["backup_digest"]) != 64:
        raise IsolatedMigrationError("permit_shape", committed=False)
    return digest


def _observe(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        state = _inspect(conn)
        migrations = [str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        indexes = [
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index' ORDER BY name")
        ]
        return {
            "state": state,
            "migrations": migrations,
            "indexes": indexes,
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0],
            "synchronous": int(conn.execute("PRAGMA synchronous").fetchone()[0]),
            "journal_mode": str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower(),
        }
    finally:
        conn.close()


def _audit(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def execute_production_037(
    db_path: Path,
    permit: dict,
    approval: dict,
    *,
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
    """Apply or roll back 037. This entry always refuses the live database."""
    refuse_live_production(Path(db_path))
    return _execute_bound_037(
        db_path, permit, approval, observed_commit=observed_commit, audit_path=audit_path,
        ledger_path=ledger_path, now=now, before_open=before_open, prepare_locked=prepare_locked,
        after_claim=after_claim, after_commit=after_commit, restore_parent=restore_parent,
        before_backup_recheck=before_backup_recheck, after_restore_file=after_restore_file,
    )


def _execute_bound_037(
    db_path: Path,
    permit: dict,
    approval: dict,
    *,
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
    """Run 037 after the caller has finished admission. Not a public bypass."""
    from cognitive_memory.storage.backup_integrity_gate import assert_space, enforce_backup_gate
    from cognitive_memory.storage.permit_ledger import PermitError, PermitLedger
    from cognitive_memory.storage.production_authorization import verify_signature
    from cognitive_memory.storage.production_change_review import (
        LIVE_PRODUCTION_MODE,
        PRODUCTION_EXECUTION_APPROVED,
    )

    target = Path(db_path)
    if LIVE_PRODUCTION_MODE != "closed" or PRODUCTION_EXECUTION_APPROVED:
        raise ProductionMigrationForbidden("live_production_mode_closed")
    if is_reparse_point(target):
        raise IsolatedMigrationError("reparse_point", committed=False)
    digest = verify_signature(permit, approval, now=now)
    verify_approval(permit, approval, observed_commit=observed_commit, now=now)
    backup = Path(permit["backup_path"])
    if backup.is_file() and file_identity(backup)["file_index"] == file_identity(target)["file_index"]:
        raise IsolatedMigrationError("backup_is_target", committed=False)
    before = _identity_view(target)
    if not _same_identity(before, _expected_identity(permit)):
        raise IsolatedMigrationError("identity_mismatch", committed=False, durable={"actual": before})
    if before_open is not None:
        before_open()
        opened = _identity_view(target)
        if not _same_identity(opened, before):
            raise IsolatedMigrationError("identity_changed_before_open", committed=False, durable={"actual": opened})
    observed = _observe(target)
    if observed["integrity"] != "ok" or observed["quick_check"] != "ok":
        raise IsolatedMigrationError("integrity_failed", committed=False)
    if observed["synchronous"] != 2 or observed["journal_mode"] != "wal":
        raise IsolatedMigrationError("storage_mode_mismatch", committed=False, durable=observed)
    if observed["migrations"] != list(permit["migrations"]) or observed["indexes"] != list(permit["indexes"]):
        raise IsolatedMigrationError("schema_snapshot_mismatch", committed=False)
    _precondition(observed["state"])
    applying = permit["operation"] == APPLY_OPERATION
    has_row = TARGET in observed["state"]["applied"]
    if applying and (observed["state"]["has_index"] or has_row):
        raise IsolatedMigrationError("already_present", committed=False)
    if not applying and not (observed["state"]["has_index"] and has_row):
        raise IsolatedMigrationError("rollback_requires_consistent_037", committed=False)
    backup_evidence = enforce_backup_gate(
        target=target,
        backup=backup,
        expected_sha256=permit["backup_sha256"],
        expected_digest=permit["backup_digest"],
        backup_identity=permit["backup_identity"],
        identify_open=sqlite_handle_identity,
        restore_parent=restore_parent,
        before_recheck=before_backup_recheck,
        after_restore_file=after_restore_file,
    )
    space = assert_space(target, backup, Path(restore_parent) if restore_parent else backup.parent)
    ledger = PermitLedger(ledger_path)
    try:
        ledger.approve(permit["permit_id"], digest, permit["operation"])
        ledger.claim(permit["permit_id"], digest)
    except PermitError as exc:
        raise IsolatedMigrationError(str(exc), committed=False, durable={"permit_state": exc.state}) from exc
    if after_claim is not None:
        after_claim()
    try:
        _audit(Path(audit_path), {
            "phase": "permit_accepted",
            "permit_id": permit["permit_id"],
            "permit_sha256": digest,
            "committed": False,
            "operation": permit["operation"],
        })
    except Exception as exc:
        _settle_uncommitted(PermitLedger(ledger_path), permit["permit_id"], target)
        raise IsolatedMigrationError("audit_write_failed", committed=False) from exc
    conn = sqlite3.connect(target)
    committed = False
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        if not _same_identity(_identity_view(target), before):
            raise IsolatedMigrationError("identity_changed_before_lock", committed=False)
        conn.execute("BEGIN IMMEDIATE")
        opened = sqlite_handle_identity(conn, target)
        path_now = file_identity(target)
        if (
            opened["file_index"] != path_now["file_index"]
            or opened["volume_serial"] != path_now["volume_serial"]
            or opened["file_index"] != before["file_index"]
            or opened["volume_serial"] != before["volume_serial"]
            or int(opened["links"]) != int(before["links"])
        ):
            conn.rollback()
            raise IsolatedMigrationError("connection_file_mismatch", committed=False)
        locked = _identity_view(target)
        if not _same_identity(locked, before):
            conn.rollback()
            raise IsolatedMigrationError("identity_changed_after_lock", committed=False)
        state = _inspect(conn)
        _precondition(state)
        if prepare_locked is not None:
            prepare_locked(conn)
        if applying:
            conn.execute(APPLY_SQL)
            cursor = conn.execute(
                "INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)",
                (TARGET, _now()),
            )
            if cursor.rowcount != 1:
                conn.rollback()
                raise IsolatedMigrationError("migration_row_not_inserted", committed=False)
        else:
            conn.execute(ROLLBACK_SQL)
            cursor = conn.execute("DELETE FROM schema_migrations WHERE id=?", (TARGET,))
            if cursor.rowcount != 1:
                conn.rollback()
                raise IsolatedMigrationError("migration_row_not_deleted", committed=False)
        conn.commit()
        committed = True
        ledger.transition(permit["permit_id"], "COMMITTED", expected={"EXECUTING"})
        if after_commit is not None:
            after_commit()
        result = {
            "outcome": "applied" if applying else "rolled_back",
            "committed": True,
            "permit_id": permit["permit_id"],
            "permit_sha256": digest,
            "permit_state": "COMMITTED",
            "approval_unchanged": True,
            "backup_gate": backup_evidence,
            "space": space,
        }
        try:
            _audit(audit_path, {"phase": "execution_committed", **result})
        except Exception as exc:
            raise IsolatedMigrationError("audit_write_failed", committed=True, durable=_durable(target)) from exc
        return result
    except IsolatedMigrationError as exc:
        if str(exc) == "audit_write_failed":
            raise
        if conn.in_transaction:
            conn.rollback()
        durable = _settle_uncommitted(ledger, permit["permit_id"], target)
        _audit(Path(audit_path), {
            "phase": "execution_failed",
            "committed": False,
            "error": str(exc),
            "permit_id": permit["permit_id"],
            "durable": durable,
        })
        raise
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        durable = _settle_uncommitted(ledger, permit["permit_id"], target) if not committed else _durable(target)
        _audit(audit_path, {
            "phase": "execution_failed",
            "committed": committed,
            "error": str(exc),
            "permit_id": permit["permit_id"],
            "durable": durable,
            "forbidden_ids": list(FORBIDDEN_IDS),
        })
        raise IsolatedMigrationError(str(exc), committed=committed, durable=durable) from exc
    finally:
        conn.close()


def _settle_uncommitted(ledger, permit_id: str, target: Path) -> dict:
    from cognitive_memory.storage.permit_ledger import PermitError

    try:
        durable = _durable(target)
    except Exception:
        try:
            ledger.transition(permit_id, "COMMIT_UNKNOWN", expected={"EXECUTING"})
        except PermitError:
            pass
        return {"unreadable": True}
    if bool(durable["has_index"]) != bool(durable["has_migration"]):
        return durable
    if not durable["has_index"]:
        try:
            ledger.transition(permit_id, "FAILED", expected={"EXECUTING"})
        except PermitError:
            pass
    return durable


def recover_production_037(db_path: Path, ledger_path: Path, permit_id: str, audit_path: Path, *, before_record=None) -> dict:
    """Read the database and update the permit. This function does not execute SQL."""
    from cognitive_memory.storage.permit_ledger import PermitError, PermitLedger

    target = Path(db_path)
    refuse_live_production(target)
    ledger = PermitLedger(ledger_path)
    row = ledger.get(permit_id)
    if row is None:
        raise IsolatedMigrationError("permit_missing", committed=False)
    if row["state"] in {"COMMITTED", "RECONCILED", "FAILED"}:
        return {"outcome": "already_recorded", "state": row["state"], "executed": False}
    if row["state"] not in {"EXECUTING", "COMMIT_UNKNOWN"}:
        raise IsolatedMigrationError("recovery_not_applicable", committed=False, durable={"permit_state": row["state"]})
    if before_record is not None:
        before_record()
    try:
        durable = _durable(target)
    except Exception as exc:
        try:
            ledger.transition(permit_id, "COMMIT_UNKNOWN", expected={"EXECUTING", "COMMIT_UNKNOWN"})
        except PermitError:
            pass
        raise IsolatedMigrationError("commit_unknown", committed=False) from exc
    index = bool(durable["has_index"])
    recorded = bool(durable["has_migration"])
    if index != recorded:
        _audit(Path(audit_path), {
            "phase": "recovery_blocked",
            "permit_id": permit_id,
            "executed": False,
            "durable": durable,
        })
        raise IsolatedMigrationError("index_migration_mismatch", committed=False, durable=durable)
    state = "RECONCILED" if index else "FAILED"
    try:
        ledger.transition(permit_id, state, expected={"EXECUTING", "COMMIT_UNKNOWN"})
    except PermitError as exc:
        raise IsolatedMigrationError(str(exc), committed=False, durable={"permit_state": exc.state}) from exc
    result = {"outcome": state.lower(), "state": state, "executed": False, "durable": durable}
    _audit(Path(audit_path), {"phase": "recovery_recorded", **result, "permit_id": permit_id})
    return result


def _expected_identity(permit: dict) -> dict:
    raw = permit["target_identity"]
    return {
        "volume_serial": str(raw["volume_serial"]).upper(),
        "file_index": int(raw["file_index"]),
        "size": int(raw["size"]),
        "links": int(raw["links"]),
        "sha256": str(raw["sha256"]),
        "wal_size": int(raw["wal_size"]),
        "wal_file_index": int(raw["wal_file_index"]),
    }
