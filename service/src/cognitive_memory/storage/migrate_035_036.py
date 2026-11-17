# -*- coding: utf-8 -*-
"""Apply only 035 then 036. Does not call apply_migrations and does not accept a 037 permit."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    ProductionMigrationForbidden,
    file_identity,
    is_reparse_point,
    refuse_live_production,
    sha256_file,
    volume_free_bytes,
)

STEP_035 = "035_cross_bank_dependency"
STEP_036 = "036_execution_context_and_cursor"
ORDER = (STEP_035, STEP_036)
REQUIRED_BASELINE = (
    "033_scenario_membership_object_index",
    "034_tms_home_bank_grant_revision",
)
FORBIDDEN_LEDGER = ("037_events_recorded_index",)
WATCHED = ("claims", "evidences", "tms_beliefs", "agent_grants", "knowledge_nodes")
TABLES_035 = (
    "cross_bank_dependency",
    "claim_evaluation_record",
    "source_head",
    "federation_inbox",
)
INDEXES_035 = (
    "idx_cbcc_dep_consumer",
    "idx_cbcc_dep_source",
    "idx_cbcc_eval_claim",
)
TABLES_036 = ("execution_job", "federation_cursor")
INDEXES_036 = ("idx_execution_job_principal",)
COLUMNS_036 = {
    "source_head": ("event_sequence",),
    "claim_evaluation_record": ("execution_id", "belief_revision"),
}
FORBIDDEN_PERMIT_MARKERS = ("APPLY_037", "ROLLBACK_037", "037_events_recorded_index", "permit_id")


class Migration035Error(RuntimeError):
    def __init__(self, code: str, *, committed: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.committed = committed


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _step_sql(step: str) -> str:
    from cognitive_memory.storage.migrations import MIGRATIONS

    for mid, sql in MIGRATIONS:
        if mid == step:
            return str(sql)
    raise Migration035Error("step_sql_missing")


def _script(conn: sqlite3.Connection, sql: str) -> None:
    for statement in [part.strip() for part in sql.split(";")]:
        if statement:
            conn.execute(statement)


def _names(conn: sqlite3.Connection, kind: str) -> set[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type=? AND name NOT LIKE 'sqlite_%'",
        (kind,),
    ).fetchall()
    return {str(row[0]) for row in rows}


def _columns(conn: sqlite3.Connection, table: str) -> list[str]:
    if table not in _names(conn, "table"):
        return []
    return [str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _ledger(conn: sqlite3.Connection) -> set[str]:
    if "schema_migrations" not in _names(conn, "table"):
        return set()
    return {str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations").fetchall()}


def _counts(conn: sqlite3.Connection) -> dict[str, int | None]:
    out: dict[str, int | None] = {}
    for table in WATCHED:
        if table not in _names(conn, "table"):
            out[table] = None
            continue
        out[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    return out


def _digest(conn: sqlite3.Connection) -> str:
    digest = hashlib.sha256()
    for table in WATCHED:
        digest.update(table.encode())
        if table not in _names(conn, "table"):
            digest.update(b"absent")
            continue
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY rowid").fetchall()
        for row in rows:
            digest.update(repr(tuple(row)).encode())
    return digest.hexdigest()


def _knowledge_scopes(conn: sqlite3.Connection) -> list[Any]:
    if "knowledge_nodes" not in _names(conn, "table"):
        return []
    columns = _columns(conn, "knowledge_nodes")
    if "scope_json" not in columns:
        return []
    return [row[0] for row in conn.execute("SELECT scope_json FROM knowledge_nodes ORDER BY rowid").fetchall()]


def _schema_ok_035(conn: sqlite3.Connection) -> bool:
    return set(TABLES_035).issubset(_names(conn, "table")) and set(INDEXES_035).issubset(_names(conn, "index"))


def _schema_ok_036(conn: sqlite3.Connection) -> bool:
    if not set(TABLES_036).issubset(_names(conn, "table")):
        return False
    if not set(INDEXES_036).issubset(_names(conn, "index")):
        return False
    for table, columns in COLUMNS_036.items():
        have = set(_columns(conn, table))
        if not set(columns).issubset(have):
            return False
    return True


def _036_started(conn: sqlite3.Connection) -> bool:
    tables = _names(conn, "table")
    indexes = _names(conn, "index")
    if set(TABLES_036) & tables or set(INDEXES_036) & indexes:
        return True
    for table, columns in COLUMNS_036.items():
        if set(columns) & set(_columns(conn, table)):
            return True
    return False


def classify_state(conn: sqlite3.Connection) -> str:
    """applied, ready, resume_036, or mixed."""
    ledger = _ledger(conn)
    has_035 = STEP_035 in ledger
    has_036 = STEP_036 in ledger
    ok_035 = _schema_ok_035(conn)
    ok_036 = _schema_ok_036(conn)
    started_035 = bool(set(TABLES_035) & _names(conn, "table") or set(INDEXES_035) & _names(conn, "index"))
    started_036 = _036_started(conn)
    if has_035 and has_036 and ok_035 and ok_036:
        return "applied"
    if not has_035 and not has_036 and not started_035 and not started_036:
        return "ready"
    if has_035 and ok_035 and not has_036 and not started_036:
        return "resume_036"
    return "mixed"


def _refuse_target(path: Path) -> Path:
    candidate = Path(path)
    refuse_live_production(candidate)
    if is_reparse_point(candidate) or is_reparse_point(candidate.parent):
        raise Migration035Error("reparse_refused")
    resolved = candidate.resolve()
    refuse_live_production(resolved)
    if resolved == LIVE_PATH.resolve():
        raise ProductionMigrationForbidden("live_production_database")
    if "Mnemosyne Memory Bank" in resolved.parts and resolved.name == "memory.db":
        raise ProductionMigrationForbidden("live_production_database")
    return resolved


def _reject_foreign_permit(document: dict[str, Any] | None) -> None:
    if not document:
        return
    blob = str(document)
    for marker in FORBIDDEN_PERMIT_MARKERS:
        if marker in blob or document.get("operation") in {"APPLY_037", "ROLLBACK_037"}:
            raise Migration035Error("foreign_permit_rejected")
    if document.get("migration_id") not in {None, STEP_035, STEP_036, "035_036"}:
        raise Migration035Error("foreign_permit_rejected")


def _preflight(
    path: Path,
    *,
    expected_sha256: str,
    probe_free: Callable[[Path], int],
) -> dict[str, Any]:
    if not path.is_file():
        raise Migration035Error("database_missing")
    ident = file_identity(path)
    if int(ident["links"]) != 1:
        raise Migration035Error("hardlink_refused")
    digest = sha256_file(path)
    if digest != expected_sha256:
        raise Migration035Error("sha256_mismatch")
    size = int(path.stat().st_size)
    if probe_free(path) < size * 3:
        raise Migration035Error("disk_space")
    return {"identity": ident, "sha256": digest, "size": size}


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=0.2, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _integrity(conn: sqlite3.Connection) -> None:
    row = conn.execute("PRAGMA integrity_check").fetchone()
    if row is None or str(row[0]) != "ok":
        raise Migration035Error("integrity_failed")


def _baseline(conn: sqlite3.Connection) -> None:
    ledger = _ledger(conn)
    if not set(REQUIRED_BASELINE).issubset(ledger):
        raise Migration035Error("baseline_missing")
    if STEP_036 in ledger and STEP_035 not in ledger:
        raise Migration035Error("036_without_035")
    for forbidden in FORBIDDEN_LEDGER:
        if forbidden in ledger:
            raise Migration035Error("unexpected_migration")


def _extra_names(conn: sqlite3.Connection, before_tables: set[str], before_indexes: set[str]) -> None:
    tables = _names(conn, "table") - before_tables
    indexes = _names(conn, "index") - before_indexes
    allowed_tables = set(TABLES_035) | set(TABLES_036)
    allowed_indexes = set(INDEXES_035) | set(INDEXES_036)
    if not tables.issubset(allowed_tables) or not indexes.issubset(allowed_indexes):
        raise Migration035Error("unexpected_schema", committed=True)


def _empty_new_tables(conn: sqlite3.Connection) -> None:
    for table in (*TABLES_035, *TABLES_036):
        if table not in _names(conn, "table"):
            continue
        count = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        if count != 0:
            raise Migration035Error("new_table_not_empty", committed=True)


def _apply_step(conn: sqlite3.Connection, step: str, *, phase: Callable[[str], None]) -> None:
    conn.execute("BEGIN IMMEDIATE")
    try:
        _script(conn, _step_sql(step))
        phase(f"before_ledger_{step}")
        conn.execute(
            "INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)",
            (step, _now()),
        )
        phase(f"before_commit_{step}")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    phase(f"after_commit_{step}")


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        # os.kill(pid, 0) is not a reliable liveness probe on Windows. Inspect
        # the process handle instead; an inaccessible process stays live here.
        import ctypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = (ctypes.c_uint, ctypes.c_int, ctypes.c_uint)
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.GetExitCodeProcess.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint))
        kernel.GetExitCodeProcess.restype = ctypes.c_int
        kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel.CloseHandle.restype = ctypes.c_int
        handle = kernel.OpenProcess(0x1000, 0, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER: no such PID
        try:
            status = ctypes.c_uint()
            return not kernel.GetExitCodeProcess(handle, ctypes.byref(status)) or status.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except (OSError, SystemError):
        return False
    return True


def _acquire_lock(lock_path: Path) -> int:
    payload = str(os.getpid()).encode()
    for _ in range(2):
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_RDWR)
        except FileExistsError:
            try:
                owner = int(lock_path.read_text(encoding="utf-8") or "0")
            except (OSError, ValueError):
                owner = 0
            if owner > 0 and not _pid_alive(owner):
                lock_path.unlink(missing_ok=True)
                continue
            raise Migration035Error("concurrent_execution")
        os.write(fd, payload)
        return fd
    raise Migration035Error("concurrent_execution")


def execute_035_036(
    path: Path,
    *,
    expected_sha256: str,
    source_label: str,
    operation: str = "APPLY_035_036",
    permit: dict[str, Any] | None = None,
    probe_free: Callable[[Path], int] | None = None,
    phase: Callable[[str], None] | None = None,
    backup_dir: Path | None = None,
) -> dict[str, Any]:
    """Apply 035 then 036 on one explicit file. The live production path is refused."""
    if operation != "APPLY_035_036":
        raise Migration035Error("operation_rejected")
    _reject_foreign_permit(permit)
    target = _refuse_target(path)
    probe = probe_free or volume_free_bytes
    hook = phase or (lambda _name: None)
    lock_path = Path(str(target) + ".035-036.lock")
    lock_fd = _acquire_lock(lock_path)
    try:
        first = _preflight(target, expected_sha256=expected_sha256, probe_free=probe)
        if backup_dir is not None:
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup = backup_dir / f"before-035-036-{first['sha256'][:12]}.db"
            backup.write_bytes(target.read_bytes())
        else:
            backup = None
        hook("after_preflight")
        again = file_identity(target)
        if again["file_index"] != first["identity"]["file_index"] or again["size"] != first["identity"]["size"]:
            raise Migration035Error("identity_changed")
        try:
            conn = _connect(target)
        except sqlite3.OperationalError as exc:
            raise Migration035Error("write_denied") from exc
        try:
            _integrity(conn)
            _baseline(conn)
            state = classify_state(conn)
            if state == "mixed":
                raise Migration035Error("mixed_stop")
            if state == "applied":
                return {
                    "ok": True,
                    "status": "already_applied",
                    "committed": True,
                    "path": str(target),
                    "sha256": first["sha256"],
                    "source_label": source_label,
                }
            before_tables = _names(conn, "table")
            before_indexes = _names(conn, "index")
            before_counts = _counts(conn)
            before_digest = _digest(conn)
            before_scopes = _knowledge_scopes(conn)
            try:
                if state == "ready":
                    _apply_step(conn, STEP_035, phase=hook)
                _apply_step(conn, STEP_036, phase=hook)
            except sqlite3.OperationalError as exc:
                raise Migration035Error("write_denied") from exc
            _integrity(conn)
            if classify_state(conn) != "applied":
                raise Migration035Error("mixed_stop", committed=True)
            _extra_names(conn, before_tables, before_indexes)
            _empty_new_tables(conn)
            after_counts = _counts(conn)
            after_digest = _digest(conn)
            after_scopes = _knowledge_scopes(conn)
            if after_counts != before_counts or after_digest != before_digest or after_scopes != before_scopes:
                raise Migration035Error("watched_rows_changed", committed=True)
            if any(value == "personal" for value in after_scopes if value not in before_scopes):
                raise Migration035Error("knowledge_bank_defaulted", committed=True)
        finally:
            conn.close()
        final = file_identity(target)
        return {
            "ok": True,
            "status": "applied",
            "committed": True,
            "path": str(target),
            "sha256_before": first["sha256"],
            "sha256_after": sha256_file(target),
            "source_label": source_label,
            "identity_before": first["identity"],
            "identity_after": final,
            "backup": str(backup) if backup else None,
            "steps": list(ORDER),
            "git_commit": os.environ.get("M035_GIT_COMMIT", ""),
        }
    finally:
        os.close(lock_fd)
        lock_path.unlink(missing_ok=True)


def inspect_commit(path: Path) -> dict[str, Any]:
    """Read-only classification after a crash. Does not continue a mixed database."""
    target = _refuse_target(path)
    conn = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True, check_same_thread=False)
    try:
        _integrity(conn)
        state = classify_state(conn)
    finally:
        conn.close()
    if state == "mixed":
        return {"ok": False, "status": "mixed_stop", "rerun_allowed": False}
    if state == "applied":
        return {"ok": True, "status": "applied", "rerun_allowed": True}
    return {"ok": True, "status": state, "rerun_allowed": True}


def restore_from_backup(target: Path, backup: Path) -> dict[str, Any]:
    """Write the backup into an existing copy. Refuses the live production file."""
    dest = _refuse_target(target)
    src = Path(backup).resolve()
    refuse_live_production(src)
    if not src.is_file():
        raise Migration035Error("backup_missing")
    before = file_identity(dest)
    payload = src.read_bytes()
    with dest.open("r+b") as handle:
        handle.seek(0)
        handle.write(payload)
        handle.truncate()
        handle.flush()
        os.fsync(handle.fileno())
    after = file_identity(dest)
    conn = _connect(dest)
    try:
        _integrity(conn)
        state = classify_state(conn)
    finally:
        conn.close()
    return {
        "ok": True,
        "status": state,
        "identity_before": before,
        "identity_after": after,
        "same_file_index": before["file_index"] == after["file_index"],
        "sha256": sha256_file(dest),
    }
