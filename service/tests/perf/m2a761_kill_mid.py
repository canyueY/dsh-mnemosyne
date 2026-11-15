# -*- coding: utf-8 -*-
"""Terminate the worker with TerminateProcess as soon as CREATE INDEX starts."""
from __future__ import annotations

import ctypes
import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

RESTORE = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\restored\memory.db"
)
DEST = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\copies\kill-mid\data\memory.db")
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
WORKER = Path(__file__).resolve().parent / "m2a761_kill_worker.py"
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A761\kill-mid.json")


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


def main() -> None:
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists():
        DEST.unlink()
    shutil.copy2(RESTORE, DEST)
    marker = DEST.with_suffix(".marker")
    committed = marker.with_suffix(".committed")
    proc = subprocess.Popen([str(PYTHON), str(WORKER), "during_create", str(DEST), str(marker)])
    while not marker.exists():
        if proc.poll() is not None:
            break
    alive = proc.poll() is None
    handle = ctypes.windll.kernel32.OpenProcess(0x0001, False, proc.pid)
    terminated = bool(ctypes.windll.kernel32.TerminateProcess(handle, 1)) if handle else False
    ctypes.windll.kernel32.CloseHandle(handle)
    proc.wait(timeout=30)
    payload = {
        "pid": proc.pid,
        "alive_at_terminate": alive,
        "terminated": terminated,
        "returncode": proc.returncode,
        "marker": marker.exists(),
        "committed_marker": committed.exists(),
        "state": _state(DEST),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(OUT))


if __name__ == "__main__":
    main()
