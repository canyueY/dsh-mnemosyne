# -*- coding: utf-8 -*-
"""Separate processes for SQLite lock, checkpoint, and multi-bank propagation."""
from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)


def _db_path(data_dir: str) -> Path:
    found = list(Path(data_dir).rglob("memory.db"))
    if not found:
        raise SystemExit("memory.db missing")
    path = found[0]
    if "mnemosyne memory bank" in str(path).lower() or "production-backup" in str(path).lower():
        raise SystemExit("refusing production path")
    return path


def _wait_release(data_dir: str, timeout: float = 20) -> None:
    release = Path(data_dir) / "release.txt"
    deadline = time.time() + timeout
    while time.time() < deadline:
        if release.exists():
            return
        time.sleep(0.02)
    raise SystemExit("release timeout")


def _read_hold(data_dir: str) -> None:
    conn = sqlite3.connect(_db_path(data_dir), timeout=5)
    conn.execute("BEGIN")
    seen = conn.execute("SELECT updated_at FROM memory_banks WHERE id='src'").fetchone()[0]
    (Path(data_dir) / "marker.txt").write_text("read:" + str(seen), encoding="utf-8")
    _wait_release(data_dir)
    again = conn.execute("SELECT updated_at FROM memory_banks WHERE id='src'").fetchone()[0]
    (Path(data_dir) / "reader-snapshot.txt").write_text(str(again), encoding="utf-8")
    conn.commit()
    conn.close()


def _write_hold(data_dir: str) -> None:
    conn = sqlite3.connect(_db_path(data_dir), timeout=5)
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("UPDATE memory_banks SET description='uncommitted-a' WHERE id='src'")
    (Path(data_dir) / "marker.txt").write_text("write-held", encoding="utf-8")
    _wait_release(data_dir)
    time.sleep(0.05)
    conn.execute("UPDATE memory_banks SET description='committed-a', updated_at='after-write' WHERE id='src'")
    conn.commit()
    conn.close()
    (Path(data_dir) / "writer-result.txt").write_text("committed-a", encoding="utf-8")


def _write_wait(data_dir: str) -> None:
    conn = sqlite3.connect(_db_path(data_dir), timeout=15)
    try:
        conn.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as exc:
        (Path(data_dir) / "waiter-result.txt").write_text("locked:" + str(exc), encoding="utf-8")
        return
    conn.execute("UPDATE memory_banks SET description='committed-b' WHERE id='src'")
    conn.commit()
    conn.close()
    (Path(data_dir) / "waiter-result.txt").write_text("committed-b", encoding="utf-8")


def _process(data_dir: str, bank: str, crash_at: str) -> None:
    from cognitive_memory.bootstrap import build_context
    from cognitive_memory.cbcc_federation import flush_notifications, process_bank

    ctx = build_context(data_dir=data_dir, token="node-token")
    path = str(ctx.db.path).lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise SystemExit("refusing production path")
    if crash_at == "flush":
        flush_notifications(ctx.db, bank)
        return
    for attempt in range(8):
        try:
            process_bank(ctx.db, bank, crash_at=None if crash_at == "-" else crash_at)
            return
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc).lower() or attempt == 7:
                raise
            time.sleep(0.25)


def main() -> None:
    mode = sys.argv[1]
    data_dir = sys.argv[2]
    if mode == "read-hold":
        _read_hold(data_dir)
    elif mode == "write-hold":
        _write_hold(data_dir)
    elif mode == "write-wait":
        _write_wait(data_dir)
    elif mode == "process":
        _process(data_dir, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "-")
    else:
        raise SystemExit("unknown mode")


if __name__ == "__main__":
    main()
