# -*- coding: utf-8 -*-
"""M1-D schema preparation. Idempotent. Does not open a caller-supplied path itself.

home_bank_id is filled only from a source row's own bank_id.
Knowledge rows with no such source stay NULL.
Grant revision 0 is not a usable authorization version; existing rows are initialized to 1.
"""

from __future__ import annotations

import sqlite3
from typing import Any


M1D_ID = "034_tms_home_bank_grant_revision"


class M1DError(RuntimeError):
    pass


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def _table(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def _add_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> bool:
    if column in _columns(conn, table):
        return False
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")
    return True


def _count(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    return int(conn.execute(sql, params).fetchone()[0])


def precheck(conn: sqlite3.Connection) -> None:
    missing = [name for name in ("tms_beliefs", "tms_justifications", "agent_grants", "claims", "evidences") if not _table(conn, name)]
    if missing:
        raise M1DError("missing_tables:" + ",".join(missing))
    beliefs = _columns(conn, "tms_beliefs")
    if "node_id" not in beliefs or "status" not in beliefs:
        raise M1DError("tms_beliefs_missing_primary_columns")
    info = list(conn.execute("PRAGMA table_info(tms_beliefs)"))
    pk = [str(row[1]) for row in info if int(row[5] or 0) > 0]
    if pk != ["node_id"]:
        raise M1DError("tms_beliefs_pk_is_not_node_id:" + ",".join(pk))


def _fill_from_source(conn: sqlite3.Connection, table: str, id_column: str, source_sql: str, where_sql: str) -> int:
    before = _count(conn, f"SELECT COUNT(*) FROM {table} WHERE home_bank_id IS NOT NULL")
    conn.execute(
        f"""
        UPDATE {table}
        SET home_bank_id = ({source_sql})
        WHERE home_bank_id IS NULL
          AND {where_sql}
        """
    )
    after = _count(conn, f"SELECT COUNT(*) FROM {table} WHERE home_bank_id IS NOT NULL")
    return after - before


def apply_m1d(conn: sqlite3.Connection) -> dict[str, Any]:
    """Apply column adds and source-owned backfill. Caller commits or rolls back."""
    precheck(conn)
    beliefs_before = _count(conn, "SELECT COUNT(*) FROM tms_beliefs")
    just_before = _count(conn, "SELECT COUNT(*) FROM tms_justifications")
    added = {
        "tms_beliefs.home_bank_id": _add_column(conn, "tms_beliefs", "home_bank_id", "home_bank_id TEXT"),
        "tms_beliefs.belief_instance_id": _add_column(
            conn, "tms_beliefs", "belief_instance_id", "belief_instance_id TEXT"
        ),
        "tms_justifications.home_bank_id": _add_column(
            conn, "tms_justifications", "home_bank_id", "home_bank_id TEXT"
        ),
        "agent_grants.revision": _add_column(
            conn, "agent_grants", "revision", "revision INTEGER NOT NULL DEFAULT 0"
        ),
    }
    claim_beliefs = _fill_from_source(
        conn,
        "tms_beliefs",
        "node_id",
        "SELECT bank_id FROM claims WHERE id = tms_beliefs.node_id AND TRIM(COALESCE(bank_id, '')) <> ''",
        "EXISTS (SELECT 1 FROM claims WHERE id = tms_beliefs.node_id AND TRIM(COALESCE(bank_id, '')) <> '')",
    )
    evidence_beliefs = _fill_from_source(
        conn,
        "tms_beliefs",
        "node_id",
        "SELECT bank_id FROM evidences WHERE id = tms_beliefs.node_id AND TRIM(COALESCE(bank_id, '')) <> ''",
        "EXISTS (SELECT 1 FROM evidences WHERE id = tms_beliefs.node_id AND TRIM(COALESCE(bank_id, '')) <> '')",
    )
    memory_beliefs = 0
    if _table(conn, "memories") and "bank_id" in _columns(conn, "memories"):
        memory_beliefs = _fill_from_source(
            conn,
            "tms_beliefs",
            "node_id",
            "SELECT bank_id FROM memories WHERE id = substr(tms_beliefs.node_id, 5) AND TRIM(COALESCE(bank_id, '')) <> ''",
            "node_id LIKE 'mem:%' AND EXISTS (SELECT 1 FROM memories WHERE id = substr(tms_beliefs.node_id, 5) AND TRIM(COALESCE(bank_id, '')) <> '')",
        )
    claim_just = _fill_from_source(
        conn,
        "tms_justifications",
        "conclusion_id",
        "SELECT bank_id FROM claims WHERE id = tms_justifications.conclusion_id AND TRIM(COALESCE(bank_id, '')) <> ''",
        "EXISTS (SELECT 1 FROM claims WHERE id = tms_justifications.conclusion_id AND TRIM(COALESCE(bank_id, '')) <> '')",
    )
    evidence_just = _fill_from_source(
        conn,
        "tms_justifications",
        "conclusion_id",
        "SELECT bank_id FROM evidences WHERE id = tms_justifications.conclusion_id AND TRIM(COALESCE(bank_id, '')) <> ''",
        "EXISTS (SELECT 1 FROM evidences WHERE id = tms_justifications.conclusion_id AND TRIM(COALESCE(bank_id, '')) <> '')",
    )
    memory_just = 0
    if _table(conn, "memories") and "bank_id" in _columns(conn, "memories"):
        memory_just = _fill_from_source(
            conn,
            "tms_justifications",
            "conclusion_id",
            "SELECT bank_id FROM memories WHERE id = substr(tms_justifications.conclusion_id, 5) AND TRIM(COALESCE(bank_id, '')) <> ''",
            "conclusion_id LIKE 'mem:%' AND EXISTS (SELECT 1 FROM memories WHERE id = substr(tms_justifications.conclusion_id, 5) AND TRIM(COALESCE(bank_id, '')) <> '')",
        )
    conn.execute(
        """
        UPDATE tms_beliefs
        SET belief_instance_id = 'tbi_' || replace(replace(node_id, ':', '_'), '/', '_')
        WHERE belief_instance_id IS NULL OR TRIM(belief_instance_id) = ''
        """
    )
    initialized = conn.execute(
        "UPDATE agent_grants SET revision = 1 WHERE revision IS NULL OR revision = 0"
    ).rowcount
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_tms_beliefs_home_node
        ON tms_beliefs(home_bank_id, node_id)
        WHERE home_bank_id IS NOT NULL
        """
    )
    report = {
        "migration_id": M1D_ID,
        "columns_added": added,
        "beliefs_before": beliefs_before,
        "beliefs_after": _count(conn, "SELECT COUNT(*) FROM tms_beliefs"),
        "justifications_before": just_before,
        "justifications_after": _count(conn, "SELECT COUNT(*) FROM tms_justifications"),
        "backfill": {
            "beliefs_from_claims": claim_beliefs,
            "beliefs_from_evidences": evidence_beliefs,
            "beliefs_from_memory_alias": memory_beliefs,
            "justifications_from_conclusion_claims": claim_just,
            "justifications_from_conclusion_evidences": evidence_just,
            "justifications_from_conclusion_memory_alias": memory_just,
        },
        "grants_initialized_to_1": int(initialized or 0),
        "assertions": assert_m1d(conn),
    }
    if report["assertions"]:
        raise M1DError("m1d_assertion_failed:" + ";".join(report["assertions"]))
    return report


def assert_m1d(conn: sqlite3.Connection) -> list[str]:
    """Return human-readable failures. Empty means the copy is consistent."""
    errors: list[str] = []
    if _count(conn, "SELECT COUNT(*) FROM tms_beliefs") != _count(
        conn, "SELECT COUNT(DISTINCT node_id) FROM tms_beliefs"
    ):
        errors.append("node_id_primary_key_lost")
    mismatch = _count(
        conn,
        """
        SELECT COUNT(*) FROM tms_beliefs b
        JOIN claims c ON c.id = b.node_id
        WHERE TRIM(COALESCE(c.bank_id, '')) <> ''
          AND b.home_bank_id IS NOT c.bank_id
        """,
    )
    if mismatch:
        errors.append(f"claim_home_mismatch:{mismatch}")
    evidence_mismatch = _count(
        conn,
        """
        SELECT COUNT(*) FROM tms_beliefs b
        JOIN evidences e ON e.id = b.node_id
        WHERE TRIM(COALESCE(e.bank_id, '')) <> ''
          AND NOT EXISTS (SELECT 1 FROM claims c WHERE c.id = b.node_id)
          AND b.home_bank_id IS NOT e.bank_id
        """,
    )
    if evidence_mismatch:
        errors.append(f"evidence_home_mismatch:{evidence_mismatch}")
    if _table(conn, "knowledge_nodes"):
        knowledge_filled = _count(
            conn,
            """
            SELECT COUNT(*) FROM tms_beliefs b
            JOIN knowledge_nodes k ON k.id = b.node_id
            WHERE b.home_bank_id IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM claims c WHERE c.id = b.node_id AND TRIM(COALESCE(c.bank_id,'')) <> '')
              AND NOT EXISTS (SELECT 1 FROM evidences e WHERE e.id = b.node_id AND TRIM(COALESCE(e.bank_id,'')) <> '')
              AND NOT EXISTS (
                SELECT 1 FROM memories m
                WHERE b.node_id = 'mem:' || m.id AND TRIM(COALESCE(m.bank_id,'')) <> ''
              )
            """,
        )
        if knowledge_filled:
            errors.append(f"knowledge_home_filled:{knowledge_filled}")
    premise_owned = _count(
        conn,
        """
        SELECT COUNT(*) FROM tms_justifications j
        WHERE j.home_bank_id IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM claims c WHERE c.id = j.conclusion_id AND c.bank_id = j.home_bank_id
          )
          AND NOT EXISTS (
            SELECT 1 FROM evidences e WHERE e.id = j.conclusion_id AND e.bank_id = j.home_bank_id
          )
          AND NOT EXISTS (
            SELECT 1 FROM memories m
            WHERE j.conclusion_id = 'mem:' || m.id AND m.bank_id = j.home_bank_id
          )
        """,
    )
    if premise_owned and _table(conn, "memories"):
        errors.append(f"justification_home_not_from_conclusion:{premise_owned}")
    zero_grants = _count(conn, "SELECT COUNT(*) FROM agent_grants WHERE revision IS NULL OR revision = 0")
    if zero_grants:
        errors.append(f"grant_revision_still_zero:{zero_grants}")
    return errors
