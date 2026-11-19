# -*- coding: utf-8 -*-
"""Apply only 038 on a copy. Does not call apply_migrations and does not open the live file."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    ProductionMigrationForbidden,
    refuse_live_production,
)

STEP = "038_cbcc_relationships_and_journal"
REQUIRED = "037_events_recorded_index"


def apply_038(path: Path) -> dict[str, str]:
    target = Path(path)
    if target.resolve() == LIVE_PATH.resolve():
        raise ProductionMigrationForbidden("live_production_database")
    refuse_live_production(target)
    conn = sqlite3.connect(target)
    try:
        applied = {
            row[0]
            for row in conn.execute("SELECT id FROM schema_migrations").fetchall()
        }
        if REQUIRED not in applied:
            raise ProductionMigrationForbidden("baseline_037_missing")
        if STEP in applied:
            return {"status": "already_applied", "step": STEP}
        from cognitive_memory.storage.migrations import MIGRATIONS

        sql = ""
        for mid, statement in MIGRATIONS:
            if mid == STEP:
                sql = statement
                break
        if not sql:
            raise ProductionMigrationForbidden("step_sql_missing")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.executescript(sql)
        conn.execute(
            "INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)",
            (STEP, now),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {"status": "applied", "step": STEP}
