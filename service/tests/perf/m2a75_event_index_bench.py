# -*- coding: utf-8 -*-
"""Compare candidate event indexes on identical synthetic rows. Not a dependency-scale run."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import statistics
import tempfile
import time
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context

TYPES = (
    "tms.dependency.created",
    "tms.dependency.changed",
    "tms.belief.recomputed",
    "memory.observed",
)
INDEXES = {
    "recorded": "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)",
    "type_recorded": "CREATE INDEX idx_events_type_recorded ON events(event_type, recorded_at, event_id)",
}
VARIANTS = {
    "none": [],
    "recorded": ["recorded"],
    "type_recorded": ["type_recorded"],
    "both": ["recorded", "type_recorded"],
}
UNREAD = """
SELECT event_id, event_type, payload_json FROM events
WHERE event_type IN (
  'tms.dependency.created', 'tms.dependency.changed', 'tms.dependency.invalidated',
  'tms.belief.recomputed', 'tms.belief.recompute_requested'
)
AND NOT EXISTS (
  SELECT 1 FROM federation_inbox
  WHERE federation_inbox.event_id = events.event_id
    AND federation_inbox.consumer_bank_id = ?
)
AND (
  json_extract(payload_json, '$.consumer_bank_id') IS NULL
  OR json_extract(payload_json, '$.consumer_bank_id') = ?
)
ORDER BY recorded_at, event_id
"""
PAGE = """
SELECT event_id, recorded_at FROM events
WHERE recorded_at > ? OR (recorded_at = ? AND event_id > ?)
ORDER BY recorded_at ASC, event_id ASC
LIMIT ?
"""
NOTICE = """
SELECT 1 FROM events
WHERE event_type='tms.belief.recomputed'
  AND json_extract(payload_json, '$.consumer_instance_id') = ?
  AND CAST(json_extract(payload_json, '$.source_revision') AS INTEGER) = ?
LIMIT 1
"""
OUTBOX = """
SELECT o.id, o.event_id, e.event_type
FROM outbox o
JOIN events e ON e.event_id = o.event_id
WHERE o.status='pending' AND (o.next_attempt_at IS NULL OR o.next_attempt_at <= ?)
  AND e.event_type NOT LIKE 'tms.dependency.%'
  AND e.event_type NOT LIKE 'tms.belief.%'
  AND e.event_type NOT LIKE 'tms.evaluation.%'
ORDER BY o.id ASC
LIMIT 32
"""


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return round(ordered[index], 6)


def _rows(count: int) -> list[tuple]:
    rows = []
    for n in range(count):
        kind = TYPES[n % len(TYPES)]
        stamp = f"2026-11-14T00:00:{n % 60:02d}Z"
        payload = {
            "consumer_bank_id": "bank-b" if n % 3 else None,
            "consumer_instance_id": "clm-b" if kind == "tms.belief.recomputed" and n % 17 == 0 else f"clm-{n % 50}",
            "source_revision": 2 if n % 17 == 0 else 1,
            "source_bank_id": "src",
            "source_object_ref": "evd",
        }
        if payload["consumer_bank_id"] is None:
            del payload["consumer_bank_id"]
        rows.append((
            f"evt-{n:08d}",
            kind,
            stamp,
            stamp,
            json.dumps(payload, sort_keys=True),
        ))
    return rows


def _explain(conn: sqlite3.Connection, sql: str, params: tuple) -> list[str]:
    return [" ".join(str(col) for col in row) for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params)]


def _time(conn: sqlite3.Connection, sql: str, params: tuple, rounds: int = 3) -> list[float]:
    samples = []
    for _ in range(rounds):
        started = time.perf_counter()
        conn.execute(sql, params).fetchall()
        samples.append(time.perf_counter() - started)
    return samples


def _page_all(conn: sqlite3.Connection, limit: int = 200) -> tuple[float, int, int]:
    seen: set[str] = set()
    recorded = ""
    event_id = ""
    started = time.perf_counter()
    pages = 0
    while True:
        rows = conn.execute(PAGE, (recorded, recorded, event_id, limit)).fetchall()
        pages += 1
        if not rows:
            break
        for row in rows:
            if row[0] in seen:
                raise SystemExit("duplicate cursor row " + row[0])
            seen.add(row[0])
        recorded, event_id = rows[-1][1], rows[-1][0]
        if len(rows) < limit:
            break
    return time.perf_counter() - started, len(seen), pages


def _prepare(data: Path, names: list[str]) -> sqlite3.Connection:
    ctx = build_context(data_dir=str(data), token="node-token")
    path = str(ctx.db.path).lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise SystemExit("refusing production path")
    conn = ctx.db.connect()
    for name in names:
        conn.execute(INDEXES[name])
    conn.commit()
    return conn


def _load(conn: sqlite3.Connection, rows: list[tuple]) -> float:
    started = time.perf_counter()
    conn.executemany(
        """
        INSERT INTO events(event_id, event_type, event_version, occurred_at, recorded_at, producer, payload_version, payload_json)
        VALUES (?, ?, 1, ?, ?, 'bench', 1, ?)
        """,
        rows,
    )
    conn.executemany(
        "INSERT INTO outbox(event_id, status, attempts, next_attempt_at, created_at, updated_at) VALUES (?, ?, 0, ?, ?, ?)",
        [(row[0], "pending" if row[1] == "memory.observed" else "sent", row[2], row[2], row[2]) for row in rows],
    )
    inbox = [(row[0], "bank-b", row[2]) for row in rows if int(row[0].split("-")[1]) % 5 == 0]
    conn.executemany(
        "INSERT INTO federation_inbox(event_id, consumer_bank_id, result, processed_at) VALUES (?, ?, 'applied', ?)",
        inbox,
    )
    conn.commit()
    return time.perf_counter() - started


def _sizes(path: Path) -> dict:
    def stat(suffix: str) -> int:
        candidate = Path(str(path) + suffix)
        return candidate.stat().st_size if candidate.exists() else 0
    conn = sqlite3.connect(path)
    indexes = [
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='events'"
        )
    ]
    sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
    journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
    conn.close()
    return {
        "db_bytes": path.stat().st_size,
        "wal_bytes": stat("-wal"),
        "event_indexes": indexes,
        "synchronous": sync,
        "journal_mode": journal,
    }


def _checkpoint(path: Path) -> dict:
    holder = sqlite3.connect(path, timeout=5)
    holder.execute("BEGIN")
    holder.execute("SELECT event_id FROM events LIMIT 1").fetchone()
    writer = sqlite3.connect(path, timeout=5)
    observed = {}
    for mode in ("PASSIVE", "FULL", "RESTART", "TRUNCATE"):
        row = writer.execute(f"PRAGMA wal_checkpoint({mode})").fetchone()
        observed[mode] = {"busy": int(row[0]), "log": int(row[1]), "checkpointed": int(row[2])}
    holder.commit()
    holder.close()
    row = writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    observed["after_release_truncate"] = {"busy": int(row[0]), "log": int(row[1]), "checkpointed": int(row[2])}
    writer.close()
    return observed


def run_size(count: int) -> list[dict]:
    rows = _rows(count)
    reports = []
    root = Path(tempfile.mkdtemp(prefix="m2a75-"))
    try:
        for name, indexes in VARIANTS.items():
            data = root / name
            conn = _prepare(data, indexes)
            path = Path(conn.execute("PRAGMA database_list").fetchone()[2])
            write_s = _load(conn, rows)
            plans = {
                "unread": _explain(conn, UNREAD, ("bank-b", "bank-b")),
                "page": _explain(conn, PAGE, ("", "", "", 50)),
                "notice": _explain(conn, NOTICE, ("clm-b", 2)),
                "outbox": _explain(conn, OUTBOX, ("2026-11-14T00:01:00Z",)),
                "by_id": _explain(conn, "SELECT recorded_at FROM events WHERE event_id=?", ("evt-00000010",)),
            }
            unread = _time(conn, UNREAD, ("bank-b", "bank-b"))
            first = _time(conn, "SELECT event_id FROM events ORDER BY recorded_at, event_id LIMIT 50", ())
            middle = rows[len(rows) // 2]
            cursor = _time(conn, PAGE, (middle[2], middle[2], middle[0], 50))
            notice = _time(conn, NOTICE, ("clm-b", 2))
            outbox = _time(conn, OUTBOX, ("2026-11-14T00:01:00Z",))
            paging_s, seen, pages = _page_all(conn)
            if seen != count:
                raise SystemExit(f"{name} paged {seen} of {count}")
            conn.close()
            reports.append({
                "events": count,
                "variant": name,
                "indexes": indexes,
                "write_seconds": round(write_s, 6),
                "unread_seconds": unread,
                "unread_p50": _percentile(unread, 50),
                "unread_p95": _percentile(unread, 95),
                "unread_p99": _percentile(unread, 99),
                "first_page_p50": _percentile(first, 50),
                "cursor_page_p50": _percentile(cursor, 50),
                "notice_p50": _percentile(notice, 50),
                "outbox_p50": _percentile(outbox, 50),
                "full_page_seconds": round(paging_s, 6),
                "pages": pages,
                "plans": plans,
                "storage": _sizes(path),
                "checkpoint": _checkpoint(path) if count == 10000 and name in {"none", "both"} else None,
            })
            print(json.dumps({
                "events": count,
                "variant": name,
                "write_seconds": reports[-1]["write_seconds"],
                "unread_p50": reports[-1]["unread_p50"],
                "first_page_p50": reports[-1]["first_page_p50"],
                "cursor_page_p50": reports[-1]["cursor_page_p50"],
                "notice_p50": reports[-1]["notice_p50"],
                "outbox_p50": reports[-1]["outbox_p50"],
                "full_page_seconds": reports[-1]["full_page_seconds"],
                "db_bytes": reports[-1]["storage"]["db_bytes"],
                "event_indexes": reports[-1]["storage"]["event_indexes"],
                "plans": plans,
            }, ensure_ascii=False), flush=True)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    return reports


def _index_failure_rolls_back() -> None:
    root = Path(tempfile.mkdtemp(prefix="m2a75-fail-"))
    try:
        ctx = build_context(data_dir=str(root), token="node-token")
        conn = ctx.db.connect()
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(INDEXES["recorded"])
        try:
            conn.execute("CREATE INDEX bad ON missing_table(id)")
            raise SystemExit("bad index was accepted")
        except sqlite3.OperationalError:
            conn.rollback()
        left = conn.execute(
            "SELECT name FROM sqlite_master WHERE name='idx_events_recorded'"
        ).fetchone()
        if left is not None:
            raise SystemExit("failed index creation left the index behind")
        mode = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
        sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
        if mode.lower() != "wal" or sync != 2:
            raise SystemExit(f"pragma changed: {mode} {sync}")
        conn.close()
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main() -> None:
    _index_failure_rolls_back()
    out = Path(os.environ.get("M2A75_OUT", r"C:\Users\残月Y\AppData\Local\Temp\m2a75-index.json"))
    all_rows = []
    for count in (1000, 10000, 100000):
        all_rows.extend(run_size(count))
    out.write_text(json.dumps(all_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
