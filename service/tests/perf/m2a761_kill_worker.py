# -*- coding: utf-8 -*-
"""Child process for OS-kill tests. It never calls the full migrator."""
from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

INDEX_SQL = "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)"
TARGET = "037_events_recorded_index"


def main() -> int:
    mode = sys.argv[1]
    db = Path(sys.argv[2])
    marker = Path(sys.argv[3])
    conn = sqlite3.connect(db)
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("BEGIN IMMEDIATE")
    if mode == "after_begin":
        marker.write_text("ready", encoding="utf-8")
        time.sleep(30)
    if mode == "during_create":
        marker.write_text("ready", encoding="utf-8")
    conn.execute(INDEX_SQL)
    if mode == "after_create":
        marker.write_text("ready", encoding="utf-8")
        time.sleep(30)
    conn.execute(
        "INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)",
        (TARGET, "2026-11-15T00:00:00Z"),
    )
    conn.commit()
    marker.with_suffix(".committed").write_text("committed", encoding="utf-8")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
