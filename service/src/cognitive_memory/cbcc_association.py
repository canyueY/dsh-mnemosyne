# -*- coding: utf-8 -*-
"""Cross-bank semantic links and conflict cases.

A link is not a claim. Confirming a case does not write the other bank.
Tables are created in the open database and are not a production migration.
"""
from __future__ import annotations

import json
from typing import Any

from cognitive_memory.cbcc_federation import FederationError, _refuse_production, grant_block_reason, _grant_row
from cognitive_memory.storage.ids import new_id


def _ensure(conn: Any) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cbcc_semantic_link (
          link_id TEXT PRIMARY KEY,
          left_bank TEXT NOT NULL,
          left_claim TEXT NOT NULL,
          left_version INTEGER NOT NULL,
          right_bank TEXT NOT NULL,
          right_claim TEXT NOT NULL,
          right_version INTEGER NOT NULL,
          relation_type TEXT NOT NULL,
          direction TEXT NOT NULL,
          rationale TEXT NOT NULL,
          rule_version TEXT NOT NULL,
          review_status TEXT NOT NULL,
          status TEXT NOT NULL,
          created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cbcc_conflict_case (
          case_id TEXT PRIMARY KEY,
          link_id TEXT NOT NULL,
          case_status TEXT NOT NULL,
          case_class TEXT NOT NULL,
          owner_bank TEXT NOT NULL,
          note TEXT NOT NULL,
          created_at TEXT NOT NULL
        )
        """
    )


def _hidden() -> dict[str, Any]:
    return {"visible": False, "link_id": None, "case_id": None, "count": None, "text": None}


def _sees(conn: Any, agent_id: str, bank: str) -> bool:
    row = _grant_row(conn, agent_id)
    if grant_block_reason(row):
        return False
    banks = [str(item) for item in json.loads(row["banks_json"] or "[]")]
    return bank in banks


def _claim(conn: Any, claim_id: str) -> Any:
    return conn.execute(
        "SELECT id, bank_id, surface, scope_json, ast_json FROM claims WHERE id=?",
        (claim_id,),
    ).fetchone()


def classify_pair(left: Any, right: Any) -> tuple[str, str]:
    """Text equality is only a candidate class. It does not merge claims."""
    if str(left["bank_id"]) == str(right["bank_id"]) and str(left["id"]) == str(right["id"]):
        return "exact", "same_row"
    left_scope = str(left["scope_json"] or "")
    right_scope = str(right["scope_json"] or "")
    left_text = str(left["surface"] or "")
    right_text = str(right["surface"] or "")
    if left_text and left_text == right_text and left_scope == right_scope:
        return "exact", "same_surface_and_scope"
    if left_text and left_text == right_text:
        return "uncertain", "same_surface_different_scope"
    if left_text and right_text and (left_text in right_text or right_text in left_text):
        return "contains", "surface_contains"
    return "uncertain", "not_determined"


def propose_link(db: Any, *, agent_id: str, left_claim: str, right_claim: str) -> dict[str, Any]:
    _refuse_production(db)
    with db.transaction() as conn:
        _ensure(conn)
        left = _claim(conn, left_claim)
        right = _claim(conn, right_claim)
        if left is None or right is None or not _sees(conn, agent_id, str(left["bank_id"])) or not _sees(conn, agent_id, str(right["bank_id"])):
            return _hidden()
        relation, rationale = classify_pair(left, right)
        link_id = new_id("link")
        conn.execute(
            """
            INSERT INTO cbcc_semantic_link(
              link_id, left_bank, left_claim, left_version, right_bank, right_claim, right_version,
              relation_type, direction, rationale, rule_version, review_status, status, created_at
            ) VALUES (?, ?, ?, 1, ?, ?, 1, ?, 'forward', ?, 'cbcc-link-1', 'candidate', 'active', datetime('now'))
            """,
            (link_id, str(left["bank_id"]), str(left["id"]), str(right["bank_id"]), str(right["id"]), relation, rationale),
        )
    return {"visible": True, "link_id": link_id, "relation_type": relation, "review_status": "candidate", "merged": False}


def open_case(db: Any, *, agent_id: str, link_id: str, owner_bank: str) -> dict[str, Any]:
    _refuse_production(db)
    with db.transaction() as conn:
        _ensure(conn)
        if not _sees(conn, agent_id, owner_bank):
            return _hidden()
        link = conn.execute("SELECT * FROM cbcc_semantic_link WHERE link_id=?", (link_id,)).fetchone()
        if link is None:
            return _hidden()
        other = str(link["right_bank"]) if str(link["left_bank"]) == owner_bank else str(link["left_bank"])
        if not _sees(conn, agent_id, other):
            case_class = "permission_invisible"
            note = "无法判断本 Bank 的外部依赖"
        elif str(link["relation_type"]) == "uncertain":
            case_class = "semantic_uncertain"
            note = "关联尚未确认"
        else:
            case_class = "needs_review"
            note = "两侧结论保持独立"
        case_id = new_id("case")
        conn.execute(
            """
            INSERT INTO cbcc_conflict_case(case_id, link_id, case_status, case_class, owner_bank, note, created_at)
            VALUES (?, ?, 'open', ?, ?, ?, datetime('now'))
            """,
            (case_id, link_id, case_class, owner_bank, note),
        )
    out = {"visible": True, "case_id": case_id, "case_status": "open", "case_class": case_class, "note": note}
    if case_class == "permission_invisible":
        out.pop("case_class", None)
        out["note"] = note
    return out


def list_cases(db: Any, *, agent_id: str) -> dict[str, Any]:
    """Cases the caller can see. Hidden cases are omitted, including their count."""
    _refuse_production(db)
    conn = db.connect()
    _ensure(conn)
    items: list[dict[str, Any]] = []
    for row in conn.execute("SELECT * FROM cbcc_conflict_case ORDER BY created_at, case_id").fetchall():
        if not _sees(conn, agent_id, str(row["owner_bank"])):
            continue
        item = {
            "case_id": str(row["case_id"]),
            "case_status": str(row["case_status"]),
            "owner_bank": str(row["owner_bank"]),
            "note": str(row["note"]),
            "writes_other_bank": False,
        }
        if str(row["case_class"]) != "permission_invisible":
            item["case_class"] = str(row["case_class"])
        items.append(item)
    return {"visible": True, "items": items, "count": len(items)}


def preview_case(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    _refuse_production(db)
    conn = db.connect()
    _ensure(conn)
    row = conn.execute("SELECT * FROM cbcc_conflict_case WHERE case_id=?", (case_id,)).fetchone()
    if row is None or not _sees(conn, agent_id, str(row["owner_bank"])):
        return _hidden()
    return {
        "visible": True,
        "case_id": case_id,
        "case_status": str(row["case_status"]),
        "note": str(row["note"]),
        "writes_other_bank": False,
    }


def confirm_case(db: Any, *, agent_id: str, case_id: str, accept: bool) -> dict[str, Any]:
    """Record the caller's decision. Beliefs in every bank stay untouched."""
    _refuse_production(db)
    before = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    with db.transaction() as conn:
        _ensure(conn)
        row = conn.execute("SELECT * FROM cbcc_conflict_case WHERE case_id=?", (case_id,)).fetchone()
        if row is None or not _sees(conn, agent_id, str(row["owner_bank"])):
            return _hidden()
        status = "resolved" if accept else "needs_review"
        conn.execute(
            "UPDATE cbcc_conflict_case SET case_status=? WHERE case_id=?",
            (status, case_id),
        )
    after = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    if before != after:
        raise FederationError("case_wrote_belief")
    return {"visible": True, "case_id": case_id, "case_status": status, "writes_other_bank": False}


def plan_case(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """A case plan has no operations. It does not call ChangePlan apply."""
    view = preview_case(db, agent_id=agent_id, case_id=case_id)
    if not view.get("visible"):
        return _hidden()
    return {
        "visible": True,
        "case_id": case_id,
        "case_status": view.get("case_status"),
        "note": view.get("note"),
        "plan_id": None,
        "ops": [],
        "apply": "refused",
        "writes_other_bank": False,
        "writes_belief": False,
    }


def apply_case_plan(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """Refuse execution. Beliefs stay as they were."""
    _refuse_production(db)
    before = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    view = preview_case(db, agent_id=agent_id, case_id=case_id)
    after = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    if before != after:
        raise FederationError("case_wrote_belief")
    if not view.get("visible"):
        return _hidden()
    return {
        "visible": True,
        "case_id": case_id,
        "applied": False,
        "detail": "case_plan_does_not_apply",
        "writes_other_bank": False,
        "writes_belief": False,
    }
