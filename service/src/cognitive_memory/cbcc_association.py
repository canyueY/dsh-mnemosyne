# -*- coding: utf-8 -*-
"""Cross-bank semantic links and conflict cases.

A link is not a claim. Confirming a case does not write the other bank.
Tables are installed by migration 038. Reads and writes never create schema.
"""
from __future__ import annotations

import json
from typing import Any

from cognitive_memory.cbcc_federation import FederationError, _refuse_production, grant_block_reason, _grant_row, read_claim_state
from cognitive_memory.storage.ids import new_id


def _ensure(conn: Any) -> None:
    for table in ("cbcc_semantic_link", "cbcc_conflict_case"):
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is None:
            raise FederationError("schema_pending:038_cbcc_relationships_and_journal")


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
        "SELECT id, bank_id, version, surface, scope_json, ast_json FROM claims WHERE id=?",
        (claim_id,),
    ).fetchone()


def _case_currentness(db: Any, conn: Any, case: Any, agent_id: str) -> str:
    """A case never turns a stored link or another Bank's belief into a current fact."""
    link = conn.execute("SELECT * FROM cbcc_semantic_link WHERE link_id=?", (case["link_id"],)).fetchone()
    if link is None:
        return "stale"
    if not (_sees(conn, agent_id, str(link["left_bank"])) and _sees(conn, agent_id, str(link["right_bank"]))):
        return "unknown"
    if str(link["status"]) != "active":
        return "stale"
    for side in ("left", "right"):
        bank = str(link[side + "_bank"])
        claim_id = str(link[side + "_claim"])
        claim = _claim(conn, claim_id)
        if claim is None or str(claim["bank_id"]) != bank or int(claim["version"]) != int(link[side + "_version"]):
            return "stale"
        if not read_claim_state(db, bank, claim_id)["verified"]:
            return "unknown"
    return "current"


def _atom(row: Any) -> dict[str, Any]:
    try:
        ast = json.loads(row["ast_json"] or "{}")
    except json.JSONDecodeError:
        ast = {}
    if not isinstance(ast, dict):
        return {}
    root = ast.get("root")
    return root if isinstance(root, dict) else ast


def classify_pair(left: Any, right: Any) -> tuple[str, str]:
    """Text equality is only a candidate class. It does not merge claims."""
    if str(left["bank_id"]) == str(right["bank_id"]) and str(left["id"]) == str(right["id"]):
        return "exact", "same_row"
    left_scope = str(left["scope_json"] or "")
    right_scope = str(right["scope_json"] or "")
    left_text = str(left["surface"] or "")
    right_text = str(right["surface"] or "")
    left_atom = _atom(left)
    right_atom = _atom(right)
    left_subject = str(left_atom.get("subject") or "")
    right_subject = str(right_atom.get("subject") or "")
    left_predicate = str(left_atom.get("predicate") or "")
    right_predicate = str(right_atom.get("predicate") or "")
    if left_subject and right_subject and left_predicate and right_predicate and left_subject == right_subject and left_predicate == right_predicate:
        left_args = [str(item) for item in (left_atom.get("arguments") or [])]
        right_args = [str(item) for item in (right_atom.get("arguments") or [])]
        if left_args != right_args:
            return "partial", "different_arguments"
        if bool(left_atom.get("negated")) != bool(right_atom.get("negated")):
            return "contradicts", "polarity"
        if str(left_atom.get("modality") or "") != str(right_atom.get("modality") or ""):
            return "qualifies", "modality"
        left_time = str(left_atom.get("valid_time") or "")
        right_time = str(right_atom.get("valid_time") or "")
        if left_time != right_time:
            return "uncertain", "valid_time_differs"
        if left_scope != right_scope:
            return "uncertain", "same_surface_different_scope"
        return "semantic_equivalent", "ast_atom"
    # Surface equality cannot override two structured claims that disagree.
    if left_atom and right_atom:
        return "uncertain", "ast_not_equivalent"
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
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'forward', ?, 'cbcc-link-1', 'candidate', 'active', datetime('now'))
            """,
            (link_id, str(left["bank_id"]), str(left["id"]), int(left["version"]), str(right["bank_id"]), str(right["id"]), int(right["version"]), relation, rationale),
        )
    return {"visible": True, "link_id": link_id, "relation_type": relation, "review_status": "candidate", "merged": False}


def open_case(db: Any, *, agent_id: str, link_id: str, owner_bank: str) -> dict[str, Any]:
    _refuse_production(db)
    with db.transaction() as conn:
        _ensure(conn)
        if not _sees(conn, agent_id, owner_bank):
            return _hidden()
        link = conn.execute("SELECT * FROM cbcc_semantic_link WHERE link_id=?", (link_id,)).fetchone()
        if link is None or owner_bank not in {str(link["left_bank"]), str(link["right_bank"])}:
            return _hidden()
        other = str(link["right_bank"]) if str(link["left_bank"]) == owner_bank else str(link["left_bank"])
        if not _sees(conn, agent_id, other):
            case_class = "permission_invisible"
            note = "无法判断本 Bank 的外部依赖"
        else:
            rationale = str(link["rationale"] or "")
            relation = str(link["relation_type"] or "")
            if rationale == "same_surface_different_scope":
                case_class = "scope_difference"
                note = "作用域不同，两侧结论保持独立"
            elif rationale == "valid_time_differs":
                case_class = "temporal_change"
                note = "有效时间不同，两侧结论保持独立"
            elif relation == "contradicts":
                case_class = "simultaneous_conflict"
                note = "极性不同，两侧结论保持独立"
            elif relation == "qualifies":
                case_class = "modality_difference"
                note = "条件或模态不同，两侧结论保持独立"
            elif relation == "partial":
                case_class = "different_object"
                note = "宾语不同，两侧结论保持独立"
            elif relation == "uncertain":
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
            "link_currentness": _case_currentness(db, conn, row, agent_id),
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
        "link_currentness": _case_currentness(db, conn, row, agent_id),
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


def refresh_link(db: Any, *, agent_id: str, link_id: str) -> dict[str, Any]:
    """Reclassify a link after a claim change. The old row stays, and beliefs do not move."""
    _refuse_production(db)
    before = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    with db.transaction() as conn:
        _ensure(conn)
        link = conn.execute("SELECT * FROM cbcc_semantic_link WHERE link_id=?", (link_id,)).fetchone()
        if link is None or not _sees(conn, agent_id, str(link["left_bank"])) or not _sees(conn, agent_id, str(link["right_bank"])):
            return _hidden()
        left = _claim(conn, str(link["left_claim"]))
        right = _claim(conn, str(link["right_claim"]))
        stale = left is None or right is None
        rationale = str(link["rationale"] or "")
        if left is not None and right is not None:
            _relation, rationale = classify_pair(left, right)
            stale = (
                _relation != str(link["relation_type"])
                or rationale != str(link["rationale"] or "")
                or int(left["version"]) != int(link["left_version"])
                or int(right["version"]) != int(link["right_version"])
                or str(left["bank_id"]) != str(link["left_bank"])
                or str(right["bank_id"]) != str(link["right_bank"])
            )
        if stale:
            conn.execute(
                """
                UPDATE cbcc_semantic_link
                SET status='stale', review_status='needs_review', rationale=?
                WHERE link_id=?
                """,
                (rationale, link_id),
            )
    after = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    if before != after:
        raise FederationError("case_wrote_belief")
    return {"visible": True, "link_id": link_id, "stale": stale, "merged": False, "writes_other_bank": False}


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


def review_case(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """A person can review the refused plan. The review does not write beliefs."""
    _refuse_production(db)
    before = _belief_rows(db)
    view = plan_case(db, agent_id=agent_id, case_id=case_id)
    if _belief_rows(db) != before:
        raise FederationError("case_wrote_belief")
    if not view.get("visible"):
        return _hidden()
    return {**view, "reviewed": True, "writes_belief": False}


def rollback_case_plan(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """No plan was applied, so there is nothing to restore."""
    _refuse_production(db)
    before = _belief_rows(db)
    view = preview_case(db, agent_id=agent_id, case_id=case_id)
    if _belief_rows(db) != before:
        raise FederationError("case_wrote_belief")
    if not view.get("visible"):
        return _hidden()
    return {
        "visible": True,
        "case_id": case_id,
        "rolled_back": False,
        "detail": "nothing_applied",
        "writes_belief": False,
        "writes_other_bank": False,
    }


def _belief_rows(db: Any) -> list:
    return [
        tuple(row)
        for row in db.connect().execute(
            "SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id"
        ).fetchall()
    ]


def review_case(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """A person can review the refused plan. The review does not write beliefs."""
    _refuse_production(db)
    before = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    view = plan_case(db, agent_id=agent_id, case_id=case_id)
    after = [
        tuple(row)
        for row in db.connect().execute("SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id").fetchall()
    ]
    if before != after:
        raise FederationError("case_wrote_belief")
    if not view.get("visible"):
        return _hidden()
    return {**view, "reviewed": True, "writes_belief": False}


def rollback_case_plan(db: Any, *, agent_id: str, case_id: str) -> dict[str, Any]:
    """No plan was applied, so there is nothing to restore."""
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
        "rolled_back": False,
        "detail": "nothing_applied",
        "writes_belief": False,
        "writes_other_bank": False,
    }
