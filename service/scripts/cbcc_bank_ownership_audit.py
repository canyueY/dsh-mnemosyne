# -*- coding: utf-8 -*-
"""Read-only Claim / Evidence / TMS bank-ownership census.

Opens SQLite with mode=ro and PRAGMA query_only. It does not migrate, update,
or create tables. Run:

  python scripts/cbcc_bank_ownership_audit.py --db PATH
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def connect_readonly(db_path: Path, *, timeout: float = 8.0) -> sqlite3.Connection:
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=timeout)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    if conn.execute("PRAGMA query_only").fetchone()[0] != 1:
        conn.close()
        raise RuntimeError("refusing to continue: query_only did not stick")
    return conn


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone()
    return row is not None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    if not _table_exists(conn, table):
        return set()
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def _one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> Any:
    return conn.execute(sql, params).fetchone()[0]


def _rows(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    return [dict(row) for row in conn.execute(sql, params)]


def audit(conn: sqlite3.Connection) -> dict[str, Any]:
    """Aggregate ownership. Selects no evidence body and writes nothing."""
    registered = []
    if _table_exists(conn, "memory_banks"):
        registered = [str(r[0]) for r in conn.execute("SELECT id FROM memory_banks ORDER BY id")]
    registered_set = set(registered)

    def bank_dist(table: str) -> dict[str, Any]:
        if "bank_id" not in _columns(conn, table):
            return {"present": False}
        total = int(_one(conn, f"SELECT COUNT(*) FROM {table}"))
        groups = _rows(
            conn,
            f"""
            SELECT COALESCE(NULLIF(TRIM(bank_id), ''), '(blank)') AS bank_id, COUNT(*) AS n
            FROM {table}
            GROUP BY 1
            ORDER BY n DESC
            """,
        )
        blank = int(_one(
            conn,
            f"SELECT COUNT(*) FROM {table} WHERE bank_id IS NULL OR TRIM(bank_id)=''",
        ))
        personal = int(_one(conn, f"SELECT COUNT(*) FROM {table} WHERE bank_id='personal'"))
        unknown = 0
        if registered_set:
            unknown = int(_one(
                conn,
                f"""
                SELECT COUNT(*) FROM {table}
                WHERE bank_id IS NOT NULL AND TRIM(bank_id)!=''
                  AND bank_id NOT IN ({",".join("?" for _ in registered_set)})
                """,
                tuple(sorted(registered_set)),
            ))
        return {
            "present": True,
            "total": total,
            "by_bank": groups,
            "blank": blank,
            "personal": personal,
            "unregistered_bank_rows": unknown,
        }

    claims = bank_dist("claims")
    evidences = bank_dist("evidences")
    if claims.get("present"):
        claims["by_lifecycle"] = _rows(
            conn,
            """
            SELECT COALESCE(NULLIF(TRIM(lifecycle), ''), '(blank)') AS lifecycle, COUNT(*) AS n
            FROM claims GROUP BY 1 ORDER BY n DESC
            """,
        )
    if evidences.get("present") and "validation_state" in _columns(conn, "evidences"):
        evidences["by_validation_state"] = _rows(
            conn,
            """
            SELECT COALESCE(NULLIF(TRIM(validation_state), ''), '(blank)') AS validation_state, COUNT(*) AS n
            FROM evidences GROUP BY 1 ORDER BY n DESC
            """,
        )

    links: dict[str, Any] = {"present": _table_exists(conn, "claim_evidence")}
    if links["present"] and claims.get("present") and evidences.get("present"):
        row = conn.execute(
            """
            SELECT
              COUNT(*) AS link_rows,
              SUM(CASE WHEN c.id IS NULL THEN 1 ELSE 0 END) AS claim_missing,
              SUM(CASE WHEN e.id IS NULL THEN 1 ELSE 0 END) AS evidence_missing,
              SUM(CASE WHEN c.id IS NOT NULL AND e.id IS NOT NULL AND c.bank_id = e.bank_id THEN 1 ELSE 0 END) AS same_owner,
              SUM(CASE WHEN c.id IS NOT NULL AND e.id IS NOT NULL AND c.bank_id != e.bank_id THEN 1 ELSE 0 END) AS cross_owner_reference
            FROM claim_evidence ce
            LEFT JOIN claims c ON c.id = ce.claim_id
            LEFT JOIN evidences e ON e.id = ce.evidence_ref
            """
        ).fetchone()
        links.update({k: int(row[k] or 0) for k in row.keys()})

    tms: dict[str, Any] = {
        "beliefs": int(_one(conn, "SELECT COUNT(*) FROM tms_beliefs")) if _table_exists(conn, "tms_beliefs") else None,
        "justifications": int(_one(conn, "SELECT COUNT(*) FROM tms_justifications")) if _table_exists(conn, "tms_justifications") else None,
    }
    if tms["beliefs"] is None or tms["justifications"] is None:
        tms["classification"] = []
        return {
            "registered_banks": registered,
            "claims": claims,
            "evidences": evidences,
            "claim_evidence": links,
            "tms": tms,
        }

    # Ownership comes only from persisted claim/evidence rows, never from id prefixes.
    invalid_premises = int(_one(
        conn,
        "SELECT COUNT(*) FROM tms_justifications WHERE json_valid(premises_json) = 0",
    ))
    tms["invalid_premises_json"] = invalid_premises
    classification = _rows(
        conn,
        """
        WITH nodes AS (
          SELECT node_id AS id FROM tms_beliefs
          UNION
          SELECT conclusion_id FROM tms_justifications
          UNION
          SELECT json_each.value
          FROM tms_justifications, json_each(tms_justifications.premises_json)
          WHERE json_valid(tms_justifications.premises_json) = 1
        ),
        tagged AS (
          SELECT
            n.id AS node_id,
            CASE WHEN c.id IS NULL THEN 0 ELSE 1 END AS is_claim,
            CASE WHEN e.id IS NULL THEN 0 ELSE 1 END AS is_evidence,
            CASE
              WHEN c.bank_id IS NOT NULL AND TRIM(c.bank_id) != '' THEN c.bank_id
              ELSE NULL
            END AS claim_bank,
            CASE
              WHEN e.bank_id IS NOT NULL AND TRIM(e.bank_id) != '' THEN e.bank_id
              ELSE NULL
            END AS evidence_bank
          FROM nodes n
          LEFT JOIN claims c ON c.id = n.id
          LEFT JOIN evidences e ON e.id = n.id
        )
        SELECT
          CASE
            WHEN is_claim = 0 AND is_evidence = 0 THEN 'orphan'
            WHEN is_claim = 1 AND is_evidence = 1 AND claim_bank IS NOT NULL
                 AND evidence_bank IS NOT NULL AND claim_bank != evidence_bank
              THEN 'id_collision_two_banks'
            WHEN is_claim = 1 AND is_evidence = 1 THEN 'id_collision_same_or_blank_bank'
            WHEN claim_bank IS NULL AND evidence_bank IS NULL THEN 'matched_blank_bank'
            ELSE 'unique_owner'
          END AS kind,
          COUNT(*) AS n
        FROM tagged
        GROUP BY 1
        ORDER BY n DESC
        """,
    )
    tms["node_classes"] = classification
    tms["node_total"] = int(sum(int(r["n"]) for r in classification))

    cross_just = conn.execute(
        """
        WITH edges AS (
          SELECT t.conclusion_id AS conclusion_id, json_each.value AS premise_id
          FROM tms_justifications t, json_each(t.premises_json)
          WHERE json_valid(t.premises_json) = 1
        )
        SELECT
          COUNT(*) AS premise_edges,
          SUM(CASE
            WHEN COALESCE(NULLIF(TRIM(cc.bank_id), ''), NULLIF(TRIM(ec.bank_id), '')) IS NOT NULL
             AND COALESCE(NULLIF(TRIM(cp.bank_id), ''), NULLIF(TRIM(ep.bank_id), '')) IS NOT NULL
             AND COALESCE(NULLIF(TRIM(cc.bank_id), ''), NULLIF(TRIM(ec.bank_id), ''))
              != COALESCE(NULLIF(TRIM(cp.bank_id), ''), NULLIF(TRIM(ep.bank_id), ''))
            THEN 1 ELSE 0 END) AS cross_bank_edges,
          COUNT(DISTINCT CASE
            WHEN COALESCE(NULLIF(TRIM(cc.bank_id), ''), NULLIF(TRIM(ec.bank_id), '')) IS NOT NULL
             AND COALESCE(NULLIF(TRIM(cp.bank_id), ''), NULLIF(TRIM(ep.bank_id), '')) IS NOT NULL
             AND COALESCE(NULLIF(TRIM(cc.bank_id), ''), NULLIF(TRIM(ec.bank_id), ''))
              != COALESCE(NULLIF(TRIM(cp.bank_id), ''), NULLIF(TRIM(ep.bank_id), ''))
            THEN e.premise_id END) AS cross_bank_premise_nodes
        FROM edges e
        LEFT JOIN claims cc ON cc.id = e.conclusion_id
        LEFT JOIN evidences ec ON ec.id = e.conclusion_id
        LEFT JOIN claims cp ON cp.id = e.premise_id
        LEFT JOIN evidences ep ON ep.id = e.premise_id
        """
    ).fetchone()
    tms["justification_edges"] = {k: int(cross_just[k] or 0) for k in cross_just.keys()}

    prefix = _rows(
        conn,
        """
        WITH nodes AS (
          SELECT node_id AS id FROM tms_beliefs
          UNION
          SELECT conclusion_id FROM tms_justifications
          UNION
          SELECT json_each.value
          FROM tms_justifications, json_each(tms_justifications.premises_json)
          WHERE json_valid(tms_justifications.premises_json) = 1
        )
        SELECT
          CASE
            WHEN instr(id, '_') > 0 THEN substr(id, 1, instr(id, '_'))
            ELSE '(no_underscore)'
          END AS id_prefix,
          COUNT(*) AS n
        FROM nodes
        GROUP BY 1
        ORDER BY n DESC
        LIMIT 12
        """,
    )
    tms["id_prefix_sample"] = prefix
    elsewhere: dict[str, int] = {}
    for table in ("memories", "knowledge_nodes"):
        cols = _columns(conn, table)
        if "id" not in cols:
            continue
        bank_expr = "m.bank_id" if "bank_id" in cols else "NULL"
        row = conn.execute(
            f"""
            WITH nodes AS (
              SELECT node_id AS id FROM tms_beliefs
              UNION
              SELECT conclusion_id FROM tms_justifications
              UNION
              SELECT json_each.value
              FROM tms_justifications, json_each(tms_justifications.premises_json)
              WHERE json_valid(tms_justifications.premises_json) = 1
            )
            SELECT COUNT(*)
            FROM nodes n
            JOIN {table} m ON m.id = n.id
            LEFT JOIN claims c ON c.id = n.id
            LEFT JOIN evidences e ON e.id = n.id
            WHERE c.id IS NULL AND e.id IS NULL
            """
        ).fetchone()
        elsewhere[table] = int(row[0])
        _ = bank_expr
    tms["orphans_found_in_other_tables"] = elsewhere
    mem_cols = _columns(conn, "memories")
    if "id" in mem_cols and "bank_id" in mem_cols:
        row = conn.execute(
            """
            WITH nodes AS (
              SELECT node_id AS id FROM tms_beliefs
              UNION
              SELECT conclusion_id FROM tms_justifications
              UNION
              SELECT json_each.value
              FROM tms_justifications, json_each(tms_justifications.premises_json)
              WHERE json_valid(tms_justifications.premises_json) = 1
            )
            SELECT
              COUNT(*) AS prefixed,
              SUM(CASE WHEN m.id IS NOT NULL THEN 1 ELSE 0 END) AS matched_memory,
              SUM(CASE WHEN m.id IS NULL THEN 1 ELSE 0 END) AS unmatched
            FROM nodes n
            LEFT JOIN memories m ON m.id = substr(n.id, 5)
            WHERE n.id LIKE 'mem:%'
            """
        ).fetchone()
        banks = _rows(
            conn,
            """
            WITH nodes AS (
              SELECT node_id AS id FROM tms_beliefs
              UNION
              SELECT conclusion_id FROM tms_justifications
              UNION
              SELECT json_each.value
              FROM tms_justifications, json_each(tms_justifications.premises_json)
              WHERE json_valid(tms_justifications.premises_json) = 1
            )
            SELECT COALESCE(NULLIF(TRIM(m.bank_id), ''), '(blank)') AS bank_id, COUNT(*) AS n
            FROM nodes n
            JOIN memories m ON m.id = substr(n.id, 5)
            WHERE n.id LIKE 'mem:%'
            GROUP BY 1
            """,
        )
        tms["memory_alias"] = {
            "prefixed": int(row["prefixed"] or 0),
            "matched_memory": int(row["matched_memory"] or 0),
            "unmatched": int(row["unmatched"] or 0),
            "by_bank": banks,
            "join": "tms node id mem:{memories.id}; bank comes from memories.bank_id",
        }
    kn_cols = _columns(conn, "knowledge_nodes")
    if "id" in kn_cols:
        scope_banks = []
        if "scope_json" in kn_cols:
            scope_banks = _rows(
                conn,
                """
                SELECT COALESCE(NULLIF(TRIM(json_extract(scope_json, '$.bank_id')), ''), '(none)') AS bank_id,
                       COUNT(*) AS n
                FROM knowledge_nodes
                GROUP BY 1
                """,
            )
        tms["knowledge_nodes"] = {
            "has_bank_id_column": "bank_id" in kn_cols,
            "scope_bank_id": scope_banks,
        }
    tms["orphan_id_sample"] = [
        str(r[0]) for r in conn.execute(
            """
            WITH nodes AS (
              SELECT node_id AS id FROM tms_beliefs
              UNION
              SELECT conclusion_id FROM tms_justifications
              UNION
              SELECT json_each.value
              FROM tms_justifications, json_each(tms_justifications.premises_json)
              WHERE json_valid(tms_justifications.premises_json) = 1
            )
            SELECT n.id FROM nodes n
            LEFT JOIN claims c ON c.id = n.id
            LEFT JOIN evidences e ON e.id = n.id
            WHERE c.id IS NULL AND e.id IS NULL
            LIMIT 8
            """
        )
    ]
    return {
        "registered_banks": registered,
        "claims": claims,
        "evidences": evidences,
        "claim_evidence": links,
        "tms": tms,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only CBCC bank ownership census")
    parser.add_argument("--db", required=True)
    parser.add_argument("--timeout", type=float, default=8.0)
    args = parser.parse_args()
    path = Path(args.db)
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = connect_readonly(path, timeout=args.timeout)
    try:
        report = audit(conn)
    finally:
        conn.close()
    ended = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["source"] = str(path)
    report["started_at"] = started
    report["ended_at"] = ended
    report["mode"] = "ro+query_only"
    report["complete"] = True
    report["permission_filter"] = False
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
