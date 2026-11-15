# -*- coding: utf-8 -*-
"""037 isolation on copies of the M2-A.7.6 restore. Does not open the live database read-write."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from cognitive_memory.storage.isolated_037 import (
    IsolatedMigrationError,
    apply_recorded_index,
    rollback_recorded_index,
)
from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity

RESTORE = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\restored\memory.db"
)
BACKUP = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\memory.backup.db"
)
ROOT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\copies")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\result.json")
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
LEGACY_SRC = Path(r"C:\Users\残月Y\AppData\Local\Temp\m1r2a-final\service\src")
HERE = Path(__file__).resolve().parent
TABLES = (
    "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
    "claims", "evidences", "memory_banks", "idempotency_keys", "agent_grants",
)
FORBIDDEN = (
    "035_cross_bank_dependency", "036_execution_context_and_cursor",
    "cross_bank_dependency", "claim_evaluation_record", "source_head",
    "federation_inbox", "execution_job", "federation_cursor",
)


def _copy(name: str) -> Path:
    dest_dir = ROOT / name / "data"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "memory.db"
    if dest.exists():
        dest.unlink()
    for suffix in ("-wal", "-shm"):
        extra = Path(str(dest) + suffix)
        if extra.exists():
            extra.unlink()
    shutil.copy2(RESTORE, dest)
    return dest


def _connect(path: Path, *, write: bool = False) -> sqlite3.Connection:
    if write:
        conn = sqlite3.connect(path)
    else:
        conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _counts(conn: sqlite3.Connection) -> dict:
    present = {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return {
        table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        for table in TABLES
        if table in present
    }


def _migrations(conn: sqlite3.Connection) -> list[str]:
    return [str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]


def _cursor(conn: sqlite3.Connection) -> dict:
    digest = hashlib.sha256()
    count = 0
    previous = None
    duplicate = 0
    for event_id, recorded_at in conn.execute(
        "SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
    ):
        key = (recorded_at, event_id)
        if previous == key:
            duplicate += 1
        previous = key
        count += 1
        digest.update(f"{recorded_at}\t{event_id}\n".encode())
    return {"rows": count, "duplicates": duplicate, "sha256": digest.hexdigest()}


def _plan(conn: sqlite3.Connection, sql: str) -> list[str]:
    return [str(row[3]) for row in conn.execute("EXPLAIN QUERY PLAN " + sql)]


def _snapshot(path: Path) -> dict:
    conn = _connect(path)
    try:
        migrations = _migrations(conn)
        return {
            "bytes": path.stat().st_size,
            "wal_bytes": Path(str(path) + "-wal").stat().st_size if Path(str(path) + "-wal").exists() else 0,
            "migrations": migrations,
            "has_035": "035_cross_bank_dependency" in migrations,
            "has_036": "036_execution_context_and_cursor" in migrations,
            "has_037": "037_events_recorded_index" in migrations,
            "index": conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
            ).fetchone(),
            "counts": _counts(conn),
            "cursor": _cursor(conn),
            "ordered_plan": _plan(
                conn, "SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
            ),
            "not_indexed_plan": _plan(
                conn, "SELECT event_id, recorded_at FROM events NOT INDEXED ORDER BY recorded_at, event_id"
            ),
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0],
            "synchronous": int(conn.execute("PRAGMA synchronous").fetchone()[0]),
            "journal_mode": str(conn.execute("PRAGMA journal_mode").fetchone()[0]),
        }
    finally:
        conn.close()


def _state(path: Path) -> dict:
    conn = _connect(path)
    try:
        migrations = _migrations(conn)
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        return {
            "index": conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
            ).fetchone()[0],
            "migration": int("037_events_recorded_index" in migrations),
            "has_035": "035_cross_bank_dependency" in migrations,
            "has_036": "036_execution_context_and_cursor" in migrations,
            "integrity": integrity,
            "quick_check": quick,
        }
    finally:
        conn.close()


def _kill(path: Path, mode: str) -> dict:
    marker = path.with_suffix(".marker")
    committed = marker.with_suffix(".committed")
    for item in (marker, committed):
        if item.exists():
            item.unlink()
    started = time.perf_counter()
    proc = subprocess.Popen(
        [str(PYTHON), str(HERE / "m2a761_kill_worker.py"), mode, str(path), str(marker)],
        cwd=str(HERE),
    )
    deadline = time.perf_counter() + 120
    while not marker.exists():
        if proc.poll() is not None or time.perf_counter() > deadline:
            break
        time.sleep(0.005)
    if mode == "during_create" and marker.exists():
        time.sleep(0.08)
    killed_at = time.perf_counter() - started
    subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True, text=True)
    proc.wait(timeout=30)
    return {
        "mode": mode,
        "pid": proc.pid,
        "marker": marker.exists(),
        "committed_marker": committed.exists(),
        "seconds_to_kill": round(killed_at, 3),
        "state": _state(path),
    }


def _legacy(data_dir: Path, mode: str) -> dict:
    env = {key: value for key, value in os.environ.items() if not key.startswith("DSH_MEMORY") and not key.startswith("MNEMOSYNE_")}
    env["PYTHONPATH"] = str(LEGACY_SRC)
    env["DSH_MEMORY_SPATIOTEMPORAL"] = "0"
    env["DSH_MEMORY_EMOTION"] = "0"
    proc = subprocess.run(
        [str(PYTHON), str(HERE / "m2a761_legacy_probe.py"), str(data_dir), mode],
        cwd=str(LEGACY_SRC.parent),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    if proc.returncode != 0:
        return {"mode": mode, "returncode": proc.returncode, "stderr": proc.stderr[-2000:]}
    return json.loads(proc.stdout)


def main() -> int:
    if not RESTORE.is_file() or not BACKUP.is_file():
        raise SystemExit("backup restore missing")
    before_live = LIVE_PATH.stat().st_size
    report: dict = {
        "live_bytes_before": before_live,
        "backup_bytes": BACKUP.stat().st_size,
        "restore_bytes": RESTORE.stat().st_size,
        "disk_full": "NOT TESTED",
    }
    validation = _copy("validation")
    before = _snapshot(validation)
    started = time.perf_counter()
    applied = apply_recorded_index(validation, file_identity(validation))
    elapsed = time.perf_counter() - started
    after = _snapshot(validation)
    repeated = apply_recorded_index(validation, file_identity(validation))
    report["validation"] = {
        "apply_seconds": round(elapsed, 3),
        "result": applied,
        "repeat": repeated,
        "before_bytes": before["bytes"],
        "after_bytes": after["bytes"],
        "wal_bytes": after["wal_bytes"],
        "counts_unchanged": before["counts"] == after["counts"],
        "counts": after["counts"],
        "cursor_unchanged": before["cursor"] == after["cursor"],
        "cursor": after["cursor"],
        "ordered_plan_before": before["ordered_plan"],
        "ordered_plan_after": after["ordered_plan"],
        "not_indexed_before": before["not_indexed_plan"],
        "not_indexed_after": after["not_indexed_plan"],
        "integrity": after["integrity"],
        "quick_check": after["quick_check"],
        "synchronous": after["synchronous"],
        "journal_mode": after["journal_mode"],
        "has_035": after["has_035"],
        "has_036": after["has_036"],
        "has_037": after["has_037"],
        "migrations_tail": after["migrations"][-4:],
    }

    fault = _copy("fault")
    holder = sqlite3.connect(fault)
    holder.execute("BEGIN IMMEDIATE")
    try:
        try:
            apply_recorded_index(fault, file_identity(fault), busy_timeout_ms=300)
            lock_result = {"raised": False}
        except IsolatedMigrationError as exc:
            lock_result = {"raised": str(exc), "committed": exc.committed, "durable": exc.durable}
    finally:
        holder.rollback()
        holder.close()
    report["lock"] = lock_result
    report["kill_after_begin"] = _kill(fault, "after_begin")
    report["kill_during_create"] = _kill(fault, "during_create")
    report["kill_after_create"] = _kill(fault, "after_create")
    conn = _connect(fault, write=True)
    conn.execute(
        """
        CREATE TRIGGER abort_037 BEFORE INSERT ON schema_migrations
        WHEN NEW.id = '037_events_recorded_index'
        BEGIN
          SELECT RAISE(ABORT, 'migration_record_rejected');
        END
        """
    )
    conn.commit()
    conn.close()
    try:
        apply_recorded_index(fault, file_identity(fault))
        insert_failure = {"raised": False}
    except IsolatedMigrationError as exc:
        insert_failure = {"raised": str(exc), "committed": exc.committed, "durable": exc.durable}
    conn = _connect(fault, write=True)
    conn.execute("DROP TRIGGER abort_037")
    conn.commit()
    conn.close()
    report["insert_failure"] = insert_failure
    report["fault_after_failures"] = _state(fault)

    mismatch = _copy("mismatch")
    conn = _connect(mismatch, write=True)
    started = time.perf_counter()
    conn.execute("CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)")
    conn.commit()
    report["mismatch_index_seconds"] = round(time.perf_counter() - started, 3)
    conn.close()
    try:
        apply_recorded_index(mismatch, file_identity(mismatch))
        report["index_without_record"] = {"raised": False}
    except IsolatedMigrationError as exc:
        report["index_without_record"] = {"raised": str(exc), "committed": exc.committed}
    conn = _connect(mismatch, write=True)
    conn.execute("DROP INDEX idx_events_recorded")
    conn.execute(
        "INSERT INTO schema_migrations(id, applied_at) VALUES ('037_events_recorded_index', '2026-11-15T00:00:00Z')"
    )
    conn.commit()
    conn.close()
    try:
        apply_recorded_index(mismatch, file_identity(mismatch))
        report["record_without_index"] = {"raised": False}
    except IsolatedMigrationError as exc:
        report["record_without_index"] = {"raised": str(exc), "committed": exc.committed}
    report["mismatch_state"] = _state(mismatch)

    legacy_db = _copy("legacy")
    apply_recorded_index(legacy_db, file_identity(legacy_db))
    legacy_dir = legacy_db.parent.parent
    report["legacy_ro"] = _legacy(legacy_dir, "ro")
    report["legacy_rw"] = _legacy(legacy_dir, "rw")
    report["legacy_after"] = {
        "counts": _snapshot(legacy_db)["counts"],
        "state": _state(legacy_db),
    }

    rollback_db = _copy("rollback")
    apply_recorded_index(rollback_db, file_identity(rollback_db))
    rolled = rollback_recorded_index(rollback_db, file_identity(rollback_db))
    report["rollback"] = {"result": rolled, "state": _state(rollback_db)}
    report["live_bytes_after"] = LIVE_PATH.stat().st_size
    report["forbidden_seen"] = FORBIDDEN
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(str(OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
