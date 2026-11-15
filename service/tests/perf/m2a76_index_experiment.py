# -*- coding: utf-8 -*-
"""Index experiments on the restored production copy. Never opens the live database."""
from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import time
from pathlib import Path

ROOT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z")
SOURCE = ROOT / "restored" / "memory.db"
WORK = ROOT / "index-experiment"
LIVE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db")
INDEX = "CREATE INDEX IF NOT EXISTS idx_events_recorded ON events(recorded_at, event_id)"
STREAM = """
EXPLAIN QUERY PLAN
SELECT event_id FROM events
ORDER BY recorded_at, event_id
LIMIT 50
"""
UNREAD = """
EXPLAIN QUERY PLAN
SELECT event_id FROM events NOT INDEXED
WHERE event_type IN (
  'tms.dependency.created', 'tms.dependency.changed', 'tms.dependency.invalidated',
  'tms.belief.recomputed', 'tms.belief.recompute_requested'
)
ORDER BY recorded_at, event_id
"""


def _refuse(path: Path) -> None:
    text = str(path).lower()
    if "mnemosyne memory bank" in text:
        raise SystemExit("refusing live production path")


def _plan(conn: sqlite3.Connection, sql: str) -> str:
    return " | ".join(" ".join(str(col) for col in row) for row in conn.execute(sql))


def _counts(conn: sqlite3.Connection) -> dict:
    out = {}
    for name in ("events", "outbox", "inbox", "tms_beliefs", "tms_justifications", "claims", "evidences", "memory_banks"):
        out[name] = int(conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])
    out["migration_037"] = int(conn.execute(
        "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
    ).fetchone()[0])
    out["index"] = int(conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
    ).fetchone()[0])
    return out


def _copy(name: str) -> Path:
    dest = WORK / name / "memory.db"
    _refuse(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE, dest)
    return dest


def _cursor_ok(conn: sqlite3.Connection) -> dict:
    seen = []
    recorded, event_id = "", ""
    while True:
        rows = conn.execute(
            """
            SELECT event_id, recorded_at FROM events
            WHERE recorded_at > ? OR (recorded_at = ? AND event_id > ?)
            ORDER BY recorded_at ASC, event_id ASC
            LIMIT 500
            """,
            (recorded, recorded, event_id),
        ).fetchall()
        if not rows:
            break
        for row in rows:
            if seen and (row[1], row[0]) < (recorded, event_id):
                raise SystemExit("cursor moved backwards")
            seen.append(row[0])
        recorded, event_id = rows[-1][1], rows[-1][0]
    duplicates = len(seen) - len(set(seen))
    return {"rows": len(seen), "duplicates": duplicates}


def main() -> None:
    _refuse(SOURCE)
    if not SOURCE.is_file():
        raise SystemExit("restored copy missing")
    if WORK.exists():
        shutil.rmtree(WORK)
    before_live = LIVE.stat().st_size
    base = _copy("baseline")
    conn = sqlite3.connect(base)
    conn.execute("PRAGMA synchronous=FULL")
    before_plan = _plan(conn, STREAM)
    before_counts = _counts(conn)
    reader = sqlite3.connect(base, timeout=0.2)
    reader.execute("BEGIN")
    reader.execute("SELECT event_id FROM events LIMIT 1").fetchone()
    started = time.perf_counter()
    locked = False
    try:
        conn.execute("BEGIN IMMEDIATE")
        locked = False
    except sqlite3.OperationalError as exc:
        locked = "locked" in str(exc).lower()
    create_wait = time.perf_counter() - started
    reader.commit()
    reader.close()
    if conn.in_transaction:
        conn.rollback()
    started = time.perf_counter()
    conn.execute(INDEX)
    conn.commit()
    create_s = time.perf_counter() - started
    after_plan = _plan(conn, STREAM)
    unread_plan = _plan(conn, UNREAD)
    after_counts = _counts(conn)
    cursor = _cursor_ok(conn)
    conn.execute(INDEX)
    conn.commit()
    repeat = _counts(conn)
    wal = Path(str(base) + "-wal")
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.commit()
    integrity = str(conn.execute("PRAGMA integrity_check").fetchone()[0])
    quick = str(conn.execute("PRAGMA quick_check").fetchone()[0])
    sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
    journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
    conn.close()

    rolled = _copy("rollback")
    roll = sqlite3.connect(rolled)
    roll.execute("BEGIN IMMEDIATE")
    roll.execute(INDEX)
    roll.rollback()
    roll_counts = _counts(roll)
    roll.close()

    killed = _copy("killed")
    worker = (
        "import sqlite3,time,sys\n"
        "conn=sqlite3.connect(sys.argv[1])\n"
        "conn.execute('BEGIN IMMEDIATE')\n"
        "open(sys.argv[2],'w').write('open')\n"
        "time.sleep(30)\n"
        "conn.execute(\"CREATE INDEX IF NOT EXISTS idx_events_recorded ON events(recorded_at, event_id)\")\n"
        "conn.commit()\n"
    )
    marker = killed.parent / "marker.txt"
    proc = subprocess.Popen(
        ["D:\\HuaweiMoveData\\Users\\残月Y\\Desktop\\桌宠\\.venv\\Scripts\\python.exe", "-c", worker, str(killed), str(marker)],
    )
    deadline = time.time() + 20
    while time.time() < deadline and not marker.exists():
        time.sleep(0.05)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], check=False, capture_output=True)
    proc.wait(timeout=20)
    kill_conn = sqlite3.connect(killed)
    kill_counts = _counts(kill_conn)
    kill_integrity = str(kill_conn.execute("PRAGMA integrity_check").fetchone()[0])
    kill_conn.close()

    holder = _copy("writer-held")
    hold = sqlite3.connect(holder)
    hold.execute("BEGIN IMMEDIATE")
    other = sqlite3.connect(holder, timeout=0.3)
    timed_out = False
    try:
        other.execute(INDEX)
    except sqlite3.OperationalError as exc:
        timed_out = "locked" in str(exc).lower()
    other.close()
    hold.rollback()
    hold.close()

    report = {
        "before_plan": before_plan,
        "after_plan": after_plan,
        "unread_plan": unread_plan,
        "reader_blocked_writer": locked,
        "reader_block_seconds": round(create_wait, 6),
        "create_seconds": round(create_s, 6),
        "before_counts": before_counts,
        "after_counts": after_counts,
        "counts_unchanged": {key: before_counts[key] == after_counts[key] for key in before_counts if key != "index"},
        "cursor": cursor,
        "repeat_index_count": repeat["index"],
        "db_bytes_after": base.stat().st_size,
        "wal_bytes_after": wal.stat().st_size if wal.exists() else 0,
        "integrity_check": integrity,
        "quick_check": quick,
        "synchronous": sync,
        "journal_mode": journal,
        "rollback_counts": roll_counts,
        "kill_counts": kill_counts,
        "kill_integrity": kill_integrity,
        "writer_timeout": timed_out,
        "disk_full": "NOT TESTED",
        "live_bytes_unchanged": LIVE.stat().st_size == before_live,
    }
    (WORK / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "create_seconds": report["create_seconds"],
        "reader_blocked_writer": locked,
        "writer_timeout": timed_out,
        "cursor": cursor,
        "integrity": integrity,
        "kill_index": kill_counts["index"],
        "rollback_index": roll_counts["index"],
        "live_unchanged": report["live_bytes_unchanged"],
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
