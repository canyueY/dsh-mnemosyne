# -*- coding: utf-8 -*-
"""Retry the two kill windows that the first run did not isolate."""
from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import time
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError, apply_recorded_index
from cognitive_memory.storage.production_guard import file_identity

RESTORE = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\restored\memory.db"
)
DEST = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\copies\kill-retry\data\memory.db")
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
WORKER = Path(__file__).resolve().parent / "m2a761_kill_worker.py"
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\kill-retry.json")


def _fresh() -> Path:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists():
        DEST.unlink()
    for suffix in ("-wal", "-shm"):
        extra = Path(str(DEST) + suffix)
        if extra.exists():
            extra.unlink()
    shutil.copy2(RESTORE, DEST)
    return DEST


def _state(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations")]
        return {
            "index": conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
            ).fetchone()[0],
            "migration": int("037_events_recorded_index" in migrations),
            "has_035": int("035_cross_bank_dependency" in migrations),
            "has_036": int("036_execution_context_and_cursor" in migrations),
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0],
        }
    finally:
        conn.close()


def _kill(path: Path, mode: str, delay: float) -> dict:
    marker = path.with_suffix(".marker")
    committed = marker.with_suffix(".committed")
    for item in (marker, committed):
        if item.exists():
            item.unlink()
    proc = subprocess.Popen([str(PYTHON), str(WORKER), mode, str(path), str(marker)])
    deadline = time.perf_counter() + 120
    while not marker.exists():
        if proc.poll() is not None or time.perf_counter() > deadline:
            break
        time.sleep(0.002)
    if delay:
        time.sleep(delay)
    alive = proc.poll() is None
    subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True, text=True)
    proc.wait(timeout=30)
    return {
        "mode": mode,
        "delay": delay,
        "pid": proc.pid,
        "alive_at_kill": alive,
        "marker": marker.exists(),
        "committed_marker": committed.exists(),
        "state": _state(path),
    }


def main() -> None:
    report = {"attempts": []}
    path = _fresh()
    report["attempts"].append(_kill(path, "during_create", 0.0))
    if report["attempts"][-1]["state"]["index"] or report["attempts"][-1]["state"]["migration"]:
        path = _fresh()
    report["after_create"] = _kill(path, "after_create", 0.0)
    if report["after_create"]["state"]["index"] or report["after_create"]["state"]["migration"]:
        path = _fresh()
    conn = sqlite3.connect(path)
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
        apply_recorded_index(path, file_identity(path))
        report["insert_failure"] = {"raised": False, "state": _state(path)}
    except IsolatedMigrationError as exc:
        report["insert_failure"] = {
            "raised": str(exc),
            "committed": exc.committed,
            "durable": exc.durable,
            "state": _state(path),
        }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(OUT))


if __name__ == "__main__":
    main()
