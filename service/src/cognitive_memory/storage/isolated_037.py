# -*- coding: utf-8 -*-
"""Apply only 037_events_recorded_index. This module does not invoke the full migrator."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from cognitive_memory.storage.migrations import MIGRATIONS
from cognitive_memory.storage.production_guard import file_identity, refuse_live_production

TARGET = "037_events_recorded_index"
INDEX_NAME = "idx_events_recorded"
FORBIDDEN_IDS = (
    "035_cross_bank_dependency",
    "036_execution_context_and_cursor",
)
FORBIDDEN_TABLES = (
    "cross_bank_dependency",
    "claim_evaluation_record",
    "source_head",
    "federation_inbox",
    "execution_job",
    "federation_cursor",
)
INDEX_SQL = "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)"
_PREFIX = frozenset(
    mid for mid, _sql in MIGRATIONS[: [mid for mid, _sql in MIGRATIONS].index("034_tms_home_bank_grant_revision") + 1]
)
# Production already has this id. This branch's migrator list jumped from 032 to 034.
_PRODUCTION_034 = _PREFIX | {"033_scenario_membership_object_index"}


class IsolatedMigrationError(RuntimeError):
    def __init__(self, message: str, *, committed: bool, durable: dict | None = None) -> None:
        super().__init__(message)
        self.committed = committed
        self.durable = durable or {}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _require_identity(path: Path, expected: dict) -> dict:
    refuse_live_production(path)
    actual = file_identity(path)
    wanted = {
        "volume_serial": str(expected["volume_serial"]).upper(),
        "file_index": int(expected["file_index"]),
        "size": int(expected["size"]),
    }
    if any(actual[key] != wanted[key] for key in wanted):
        raise IsolatedMigrationError(
            "identity_mismatch",
            committed=False,
            durable={"actual": actual, "expected": wanted},
        )
    return actual


def _inspect(conn: sqlite3.Connection) -> dict:
    tables = {
        str(row[0])
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    if "schema_migrations" not in tables:
        raise IsolatedMigrationError("schema_migrations_missing", committed=False)
    applied = {
        str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations")
    }
    index_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND name=?",
        (INDEX_NAME,),
    ).fetchone()
    columns = {
        str(row[1]) for row in conn.execute("PRAGMA table_info(events)")
    } if "events" in tables else set()
    return {
        "applied": applied,
        "has_index": index_row is not None,
        "index_sql": None if index_row is None else str(index_row[0]),
        "tables": tables,
        "event_columns": columns,
    }


def _precondition(state: dict) -> None:
    applied = state["applied"]
    forbidden_ids = sorted(set(FORBIDDEN_IDS) & applied)
    forbidden_tables = sorted(set(FORBIDDEN_TABLES) & state["tables"])
    if forbidden_ids or forbidden_tables:
        raise IsolatedMigrationError(
            "forbidden_schema_present",
            committed=False,
            durable={"ids": forbidden_ids, "tables": forbidden_tables},
        )
    baseline = applied - {TARGET}
    if baseline not in (_PREFIX, _PRODUCTION_034):
        raise IsolatedMigrationError(
            "schema_is_not_034",
            committed=False,
            durable={
                "missing_from_production_034": sorted(_PRODUCTION_034 - baseline),
                "extras": sorted(baseline - _PRODUCTION_034),
            },
        )
    if "events" not in state["tables"] or not {"event_id", "recorded_at"} <= state["event_columns"]:
        raise IsolatedMigrationError("events_shape_mismatch", committed=False)
    has_row = TARGET in applied
    if state["has_index"] and not has_row:
        raise IsolatedMigrationError(
            "index_without_migration_record",
            committed=False,
            durable={"index_sql": state["index_sql"]},
        )
    if has_row and not state["has_index"]:
        raise IsolatedMigrationError("migration_record_without_index", committed=False)
    if state["has_index"] and "idx_events_recorded" not in (state["index_sql"] or ""):
        raise IsolatedMigrationError("unexpected_index_sql", committed=False, durable={"index_sql": state["index_sql"]})


def _durable(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        state = _inspect(conn)
        return {
            "has_index": state["has_index"],
            "has_migration": TARGET in state["applied"],
            "forbidden_ids": sorted(set(FORBIDDEN_IDS) & state["applied"]),
            "forbidden_tables": sorted(set(FORBIDDEN_TABLES) & state["tables"]),
        }
    finally:
        conn.close()


def _recheck_locked_identity(path: Path, actual: dict) -> None:
    locked = file_identity(path)
    if (
        locked["volume_serial"] != actual["volume_serial"]
        or int(locked["file_index"]) != int(actual["file_index"])
        or int(locked["links"]) != int(actual["links"])
    ):
        raise IsolatedMigrationError("identity_changed_after_lock", committed=False)


def apply_recorded_index(path: Path, expected_identity: dict, *, busy_timeout_ms: int = 5000) -> dict:
    """Create idx_events_recorded and record 037 in one transaction."""
    target = Path(path)
    actual = _require_identity(target, expected_identity)
    conn = sqlite3.connect(target)
    committed = False
    try:
        conn.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        state = _inspect(conn)
        _precondition(state)
        if state["has_index"] and TARGET in state["applied"]:
            return {"outcome": "already_applied", "committed": False, "wrote": False}
        conn.execute("BEGIN IMMEDIATE")
        _recheck_locked_identity(target, actual)
        state = _inspect(conn)
        _precondition(state)
        if state["has_index"] or TARGET in state["applied"]:
            conn.rollback()
            raise IsolatedMigrationError("state_changed_before_write", committed=False)
        conn.execute(INDEX_SQL)
        cursor = conn.execute(
            "INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)",
            (TARGET, _now()),
        )
        if cursor.rowcount != 1:
            conn.rollback()
            raise IsolatedMigrationError("migration_row_not_inserted", committed=False)
        conn.commit()
        committed = True
        return {"outcome": "applied", "committed": True, "wrote": True}
    except IsolatedMigrationError:
        if conn.in_transaction:
            conn.rollback()
        raise
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        raise IsolatedMigrationError(str(exc), committed=committed, durable=_durable(target)) from exc
    finally:
        conn.close()


def rollback_recorded_index(path: Path, expected_identity: dict, *, busy_timeout_ms: int = 5000) -> dict:
    """Drop the 037 index and its migration row in one transaction."""
    target = Path(path)
    actual = _require_identity(target, expected_identity)
    conn = sqlite3.connect(target)
    committed = False
    try:
        conn.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        state = _inspect(conn)
        _precondition(state)
        has_row = TARGET in state["applied"]
        if not state["has_index"] and not has_row:
            return {"outcome": "absent", "committed": False, "wrote": False}
        conn.execute("BEGIN IMMEDIATE")
        _recheck_locked_identity(target, actual)
        state = _inspect(conn)
        _precondition(state)
        conn.execute("DROP INDEX idx_events_recorded")
        cursor = conn.execute(
            "DELETE FROM schema_migrations WHERE id=?",
            (TARGET,),
        )
        if cursor.rowcount != 1:
            conn.rollback()
            raise IsolatedMigrationError("migration_row_not_deleted", committed=False)
        conn.commit()
        committed = True
        return {"outcome": "rolled_back", "committed": True, "wrote": True}
    except IsolatedMigrationError:
        if conn.in_transaction:
            conn.rollback()
        raise
    except Exception as exc:
        if conn.in_transaction:
            conn.rollback()
        raise IsolatedMigrationError(str(exc), committed=committed, durable=_durable(target)) from exc
    finally:
        conn.close()
