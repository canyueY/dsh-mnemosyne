# -*- coding: utf-8 -*-
"""Read a database with the frozen production code. This process does not write."""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from cognitive_memory.storage.db import Database

path = Path(os.environ["M2A77_DB"])
before = path.stat().st_size
result = {"path": str(path), "size_before": before, "writes": False}
try:
    database = Database(path, startup_read_only=True)
    database.ensure_schema()
    result["ensure_schema"] = "ok"
except Exception as exc:
    result["ensure_schema"] = type(exc).__name__ + ":" + str(exc)

conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
try:
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    forbidden = [
        name for name in (
            "cross_bank_dependency",
            "claim_evaluation_record",
            "source_head",
            "federation_inbox",
            "execution_job",
            "federation_cursor",
        ) if name in tables
    ]
    migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
    result["forbidden_tables"] = forbidden
    result["has_035"] = "035_cross_bank_dependency" in migrations
    result["has_036"] = "036_execution_context_and_cursor" in migrations
    result["has_037"] = "037_events_recorded_index" in migrations
    result["has_index"] = conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
    ).fetchone()[0]
    result["cursor"] = [
        row[0] for row in conn.execute(
            "SELECT event_id FROM events ORDER BY recorded_at, event_id LIMIT 5"
        )
    ]
    counts = {}
    for name in (
        "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
        "claims", "evidences", "memory_banks", "idempotency_keys", "agent_grants",
    ):
        if name in tables:
            counts[name] = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    result["counts"] = counts
finally:
    conn.close()
result["size_after"] = path.stat().st_size
print(json.dumps(result, ensure_ascii=False, sort_keys=True))
