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
    "statement",
}
IDENTITY_KEYS = {"volume_serial", "file_index", "size", "links", "sha256"}


def canonical_permit(permit: dict) -> bytes:
    return json.dumps(permit, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def permit_sha256(permit: dict) -> str:
    return hashlib.sha256(canonical_permit(permit)).hexdigest()


def _parse_time(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _identity_view(path: Path) -> dict:
    ident = file_identity(path)
    return {
        "volume_serial": ident["volume_serial"],
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
        "links": int(ident["links"]),
        "sha256": sha256_file(path),
    }


def _same_identity(left: dict, right: dict) -> bool:
    return all(left[key] == right[key] for key in IDENTITY_KEYS)


def verify_approval(permit: dict, approval: dict, *, observed_commit: str, now: datetime | None = None) -> str:
    """Confirm the permit is approved. This does not mean the migration ran."""
    if set(permit.keys()) != PERMIT_KEYS:
        raise IsolatedMigrationError("permit_shape", committed=False)
    if approval.get("decision") != "approved":
        raise IsolatedMigrationError("approval_not_granted", committed=False)
    if "executed" in approval or "execution_status" in approval:
        raise IsolatedMigrationError("approval_must_not_claim_execution", committed=False)
    digest = permit_sha256(permit)
    if approval.get("permit_sha256") != digest or approval.get("permit_id") != permit["permit_id"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    if permit["git_commit"] != observed_commit:
        raise IsolatedMigrationError("git_commit_mismatch", committed=False)
    if permit["migration_id"] != TARGET:
        raise IsolatedMigrationError("migration_id_not_permitted", committed=False)
    if permit["operation"] not in {"apply", "rollback"}:
        raise IsolatedMigrationError("operation_not_permitted", committed=False)
    expected_sql = APPLY_SQL if permit["operation"] == "apply" else ROLLBACK_SQL
    if permit["sql"] != expected_sql:
        raise IsolatedMigrationError("sql_not_permitted", committed=False)
    moment = now or datetime.now(timezone.utc)
    if moment >= _parse_time(permit["expires_at"]):
        raise IsolatedMigrationError("permit_expired", committed=False)
    window = permit["maintenance_window"]
    if moment < _parse_time(window["not_before"]) or moment >= _parse_time(window["not_after"]):
        raise IsolatedMigrationError("outside_maintenance_window", committed=False)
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
    now: datetime | None = None,
    before_open=None,
    prepare_locked=None,
    after_commit=None,
) -> dict:
    """Apply or roll back 037. The approval file is only read, never updated."""
    target = Path(db_path)
    refuse_live_production(target)
    if is_reparse_point(target):
        raise IsolatedMigrationError("reparse_point", committed=False)
    digest = verify_approval(permit, approval, observed_commit=observed_commit, now=now)
    backup = Path(permit["backup_path"])
    if not backup.is_file():
        raise IsolatedMigrationError("backup_missing", committed=False)
    if sha256_file(backup) != permit["backup_sha256"]:
        raise IsolatedMigrationError("backup_sha256_mismatch", committed=False)
    if file_identity(backup)["file_index"] == file_identity(target)["file_index"]:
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
    applying = permit["operation"] == "apply"
    has_row = TARGET in observed["state"]["applied"]
    if applying and (observed["state"]["has_index"] or has_row):
        raise IsolatedMigrationError("already_present", committed=False)
    if not applying and not (observed["state"]["has_index"] and has_row):
        raise IsolatedMigrationError("rollback_requires_consistent_037", committed=False)
    _audit(Path(audit_path), {
        "phase": "permit_accepted",
        "permit_id": permit["permit_id"],
        "permit_sha256": digest,
        "committed": False,
        "operation": permit["operation"],
    })
    conn = sqlite3.connect(target)
    committed = False
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        if not _same_identity(_identity_view(target), before):
            raise IsolatedMigrationError("identity_changed_before_lock", committed=False)
        conn.execute("BEGIN IMMEDIATE")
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
        if after_commit is not None:
            after_commit()
        result = {
            "outcome": "applied" if applying else "rolled_back",
            "committed": True,
            "permit_id": permit["permit_id"],
            "permit_sha256": digest,
            "approval_unchanged": True,
        }
        _audit(audit_path, {"phase": "execution_committed", **result})
        return result
    except IsolatedMigrationError as exc:
        if conn.in_transaction:
            conn.rollback()
        _audit(Path(audit_path), {
            "phase": "execution_failed",
            "committed": False,
            "error": str(exc),
            "permit_id": permit["permit_id"],
            "durable": _durable(target),
        })
        raise
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        try:
            durable = _durable(target)
        except Exception:
            durable = {"unreadable": True}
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


def _expected_identity(permit: dict) -> dict:
    raw = permit["target_identity"]
    return {
        "volume_serial": str(raw["volume_serial"]).upper(),
        "file_index": int(raw["file_index"]),
        "size": int(raw["size"]),
        "links": int(raw["links"]),
        "sha256": str(raw["sha256"]),
    }
