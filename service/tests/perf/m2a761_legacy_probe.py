# -*- coding: utf-8 -*-
"""Read a copied database with production code 1af4567. No service start."""
from __future__ import annotations

import hashlib
import json
import os
import sys

for key in list(os.environ):
    if key.startswith("DSH_MEMORY") or key.startswith("MNEMOSYNE_"):
        os.environ.pop(key, None)
os.environ["DSH_MEMORY_SPATIOTEMPORAL"] = "0"
os.environ["DSH_MEMORY_EMOTION"] = "0"

from cognitive_memory.bootstrap import build_context


def main() -> int:
    data_dir = sys.argv[1]
    mode = sys.argv[2]
    ctx = build_context(
        data_dir=data_dir,
        token="legacy-probe",
        startup_read_only=(mode == "ro"),
    )
    conn = ctx.db.connect()
    migrations = [str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
    names = [
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    ]
    plan = [
        str(row[3])
        for row in conn.execute(
            "EXPLAIN QUERY PLAN SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
        )
    ]
    not_indexed = [
        str(row[3])
        for row in conn.execute(
            "EXPLAIN QUERY PLAN SELECT event_id, recorded_at FROM events NOT INDEXED ORDER BY recorded_at, event_id"
        )
    ]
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
    counts = {}
    for table in (
        "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
        "claims", "evidences", "memory_banks", "idempotency_keys", "agent_grants",
    ):
        if table in names:
            counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    payload = {
        "mode": mode,
        "migrations_tail": migrations[-3:],
        "has_035": any(item.startswith("035_") for item in migrations),
        "has_036": any(item.startswith("036_") for item in migrations),
        "has_037": "037_events_recorded_index" in migrations,
        "forbidden_tables": [
            name for name in names
            if name in {
                "cross_bank_dependency", "claim_evaluation_record", "source_head",
                "federation_inbox", "execution_job", "federation_cursor",
            }
        ],
        "plan": plan,
        "not_indexed_plan": not_indexed,
        "cursor_rows": count,
        "cursor_duplicates": duplicate,
        "cursor_sha256": digest.hexdigest(),
        "counts": counts,
        "schema_changed": False,
    }
    ctx.db.close()
    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
