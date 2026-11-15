# -*- coding: utf-8 -*-
"""Probe whether SQLite can fail quick_check without failing integrity_check."""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path


def _one(conn: sqlite3.Connection, pragma: str) -> str:
    try:
        return str(conn.execute(pragma).fetchall())
    except sqlite3.DatabaseError as exc:
        return type(exc).__name__ + ":" + str(exc)


def checks(path: Path) -> tuple[str, str]:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        return _one(conn, "PRAGMA quick_check"), _one(conn, "PRAGMA integrity_check")
    finally:
        conn.close()


def build(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA page_size=4096")
    conn.execute("CREATE TABLE schema_migrations(id TEXT PRIMARY KEY, applied_at TEXT)")
    conn.execute("CREATE TABLE events(event_id TEXT PRIMARY KEY, recorded_at TEXT)")
    conn.execute("CREATE INDEX idx_events ON events(recorded_at, event_id)")
    conn.executemany(
        "INSERT INTO events(event_id, recorded_at) VALUES (?, '2020-01-01T00:00:00Z')",
        [(f"e{i:04d}",) for i in range(200)],
    )
    conn.commit()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()


def main() -> None:
    print("sqlite", sqlite3.sqlite_version)
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        good = base / "good.db"
        build(good)
        print("good", checks(good))
        raw = good.read_bytes()
        page = 4096
        variants = {
            "page2_header": 100,
            "page1_freelist": 32,
            "last_page_tail": len(raw) - 20,
            "index_page_guess": page * 3 + 100,
        }
        for name, offset in variants.items():
            damaged = base / f"{name}.db"
            blob = bytearray(raw)
            if offset < len(blob):
                blob[offset] ^= 0xFF
            damaged.write_bytes(blob)
            print(name, checks(damaged))
        # index text change inside a leaf, may or may not hit a pointer
        indexed = base / "index-text.db"
        blob = bytearray(raw)
        needle = b"e0001"
        at = blob.find(needle)
        print("needle", at)
        if at > 0:
            blob[at + 4] = ord("Z")
            indexed.write_bytes(blob)
            print("index-text", checks(indexed))
        roots = sqlite3.connect(good).execute(
            "SELECT name, rootpage FROM sqlite_master WHERE type IN ('table','index')"
        ).fetchall()
        print("roots", roots)
        for name, root in roots:
            if root is None or int(root) < 2:
                continue
            damaged = base / f"cell-{name}.db"
            blob = bytearray(raw)
            start = int(root) * page + 40
            blob[start] ^= 0x5A
            damaged.write_bytes(blob)
            print(f"cell-{name}", checks(damaged))
        found = 0
        for offset in range(0, len(raw), 17):
            blob = bytearray(raw)
            blob[offset] ^= 0xFF
            damaged = base / "scan.db"
            damaged.write_bytes(blob)
            quick, integrity = checks(damaged)
            quick_bad = "ok" not in quick
            integrity_bad = "ok" not in integrity
            if quick_bad and not integrity_bad:
                print("QUICK_ONLY", offset, quick, integrity)
                found += 1
                if found >= 3:
                    break
        print("quick_only_found", found)


if __name__ == "__main__":
    main()
