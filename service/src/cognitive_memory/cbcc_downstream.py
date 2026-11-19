# -*- coding: utf-8 -*-
"""Downstream read model for one knowledge row.

Current trust comes from read_claim_state and the caller's grant.
validation_json records the last sync. It is not a second authority.
"""
from __future__ import annotations

import json
from typing import Any

from cognitive_memory.cbcc_federation import (
    FederationError,
    _refuse_production,
    _require_grant,
    get_dependency,
    read_claim_state,
)
from cognitive_memory.knowledge.models import KnowledgeStatus
from cognitive_memory.knowledge.store import KnowledgeStore


def _hidden() -> dict[str, Any]:
    return {
        "visible": False,
        "verified": False,
        "belief": None,
        "body": None,
        "text": None,
        "sync_status": None,
        "cognitive_status": None,
        "propagation_status": None,
    }


def _loads(raw: str, fallback: Any) -> Any:
    try:
        return json.loads(raw or "")
    except json.JSONDecodeError:
        return fallback


def _knowledge_row(db: Any, knowledge_id: str) -> dict[str, Any] | None:
    row = db.connect().execute(
        "SELECT * FROM knowledge_nodes WHERE id=?",
        (knowledge_id,),
    ).fetchone()
    if row is None:
        return None
    return KnowledgeStore._row(row)


def _claim_bank(db: Any, claim_id: str) -> str | None:
    row = db.connect().execute("SELECT bank_id FROM claims WHERE id=?", (claim_id,)).fetchone()
    if row is None:
        return None
    return str(row["bank_id"])


def _revisions(db: Any, bank: str, claim_id: str) -> dict[str, int]:
    claim_head = db.connect().execute(
        """
        SELECT revision FROM source_head
        WHERE source_bank_id=? AND source_object_ref=?
        """,
        (bank, claim_id),
    ).fetchone()
    sources = db.connect().execute(
        """
        SELECT source_bank_id, source_object_ref, source_revision
        FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=?
        ORDER BY dependency_id
        """,
        (bank, claim_id),
    ).fetchall()
    return {
        "claim": int(claim_head["revision"]) if claim_head is not None else 0,
        "sources": {
            str(row["source_bank_id"]) + ":" + str(row["source_object_ref"]): int(row["source_revision"] or 0)
            for row in sources
        },
    }


def _allowed(db: Any, agent_id: str, bank: str, claim_id: str) -> bool:
    rows = db.connect().execute(
        """
        SELECT dependency_id FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=?
        ORDER BY dependency_id
        """,
        (bank, claim_id),
    ).fetchall()
    if not rows:
        try:
            _require_grant(db.connect(), agent_id, bank, "memory.read")
        except FederationError:
            return False
        return True
    try:
        get_dependency(db, str(rows[0]["dependency_id"]), agent_id=agent_id, admin=False)
    except FederationError:
        return False
    return True


def _aggregation(cited: list[str], upstream: list[str], validation: dict[str, Any]) -> str:
    if len(cited) + len(upstream) <= 1:
        return "all"
    mode = str(validation.get("aggregation") or "")
    if mode in {"all", "any"}:
        return mode
    return "unknown"


def _reason_codes(db: Any, bank: str, claim_id: str) -> list[str]:
    rows = db.connect().execute(
        """
        SELECT dependency_status FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=?
        """,
        (bank, claim_id),
    ).fetchall()
    mapping = {
        "RETIRED": "SOURCE_INVALIDATED",
        "SOURCE_REVOKED": "SOURCE_REVOKED",
        "SOURCE_EXPIRED": "SOURCE_EXPIRED",
        "ACCESS_UNAVAILABLE": "ACCESS_UNAVAILABLE",
        "STALE": "STALE",
        "REVALIDATION_REQUIRED": "STALE",
    }
    found = []
    for row in rows:
        code = mapping.get(str(row["dependency_status"]))
        if code and code not in found:
            found.append(code)
    return found


def assess_knowledge(
    db: Any,
    knowledge_id: str,
    *,
    agent_id: str | None,
    _stack: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Recompute one knowledge row. A stored validated status is not consulted."""
    _refuse_production(db)
    if knowledge_id in _stack:
        return {
            "visible": True,
            "verified": False,
            "belief": None,
            "body": None,
            "text": None,
            "sync_status": "UNKNOWN",
            "cognitive_status": "proposed",
            "propagation_status": "synced",
            "aggregation": "unknown",
            "revisions": {},
            "revalidation_reason": "cycle",
            "reason_codes": ["cycle"],
            "knowledge_status": "",
        }
    row = _knowledge_row(db, knowledge_id)
    if row is None:
        return _hidden()
    validation = dict(row.get("validation") or {})
    cited = [str(item) for item in row.get("claim_ids") or [] if str(item)]
    upstream = [str(item) for item in validation.get("upstream_knowledge") or [] if str(item)]
    gates = []
    revisions: dict[str, Any] = {}
    reasons: list[str] = []
    for claim_id in cited:
        bank = _claim_bank(db, claim_id)
        if bank is None:
            return _hidden()
        if agent_id is not None and not _allowed(db, agent_id, bank, claim_id):
            return _hidden()
        state = read_claim_state(db, bank, claim_id)
        gates.append(state)
        revisions[claim_id] = _revisions(db, bank, claim_id)
        for code in _reason_codes(db, bank, claim_id):
            if code not in reasons:
                reasons.append(code)
    upstream_views = []
    for item_id in upstream:
        child = assess_knowledge(db, item_id, agent_id=agent_id, _stack=_stack + (knowledge_id,))
        if not child["visible"]:
            return _hidden()
        upstream_views.append(child)
        revisions[item_id] = {"sync_status": child["sync_status"], "verified": child["verified"]}
    mode = _aggregation(cited, upstream, validation)
    supports = [
        bool(item.get("verified")) and item.get("current_belief") == "in" for item in gates
    ] + [bool(item.get("verified")) for item in upstream_views]
    verified = False
    sync = "UNKNOWN"
    belief = None
    propagation = "synced"
    if any(str(item.get("propagation_status")) == "human_required" for item in gates) or any(
        item.get("sync_status") == "BLOCKED" for item in upstream_views
    ):
        sync = "BLOCKED"
        propagation = "human_required"
        if "BLOCKED" not in reasons:
            reasons.append("BLOCKED")
    elif any(str(item.get("propagation_status")) != "synced" for item in gates) or any(
        item.get("sync_status") == "STALE" for item in upstream_views
    ):
        sync = "STALE"
        propagation = "PENDING_REVALIDATION"
        if "STALE" not in reasons:
            reasons.append("STALE")
    elif mode == "unknown" or "cycle" in reasons or any("cycle" in (item.get("reason_codes") or []) for item in upstream_views):
        sync = "UNKNOWN"
        propagation = "synced"
        if any("cycle" in (item.get("reason_codes") or []) for item in upstream_views) and "cycle" not in reasons:
            reasons.append("cycle")
    elif mode == "any":
        verified = any(supports)
        sync = "CURRENT"
        belief = "in" if verified else None
    else:
        verified = bool(supports) and all(supports)
        sync = "CURRENT"
        belief = "in" if verified else None
    cognitive = "validated" if verified else "proposed"
    reason = "tms_in" if verified else "propagation_pending" if sync in {"STALE", "BLOCKED"} else "cycle" if "cycle" in reasons else "tms_unknown"
    text = str(row.get("description") or "") if verified else None
    return {
        "visible": True,
        "verified": verified,
        "belief": belief,
        "body": None,
        "text": text,
        "sync_status": sync,
        "cognitive_status": cognitive,
        "propagation_status": propagation,
        "aggregation": mode,
        "revisions": revisions,
        "revalidation_reason": reason,
        "reason_codes": reasons,
        "knowledge_status": str(row.get("status") or ""),
    }


def project_knowledge(
    db: Any,
    *,
    agent_id: str,
    knowledge_id: str,
    cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Isolated retrieval projection. Cached verified content is not reused."""
    decision = assess_knowledge(db, knowledge_id, agent_id=agent_id)
    if cache and (cache.get("verified") or cache.get("body") or cache.get("text")) and not decision["verified"]:
        decision = dict(decision)
        decision["cache_rejected"] = True
    decision.pop("revisions", None)
    decision.pop("knowledge_status", None)
    return decision


def agent_fragment(db: Any, *, agent_id: str, knowledge_id: str, cache: dict[str, Any] | None = None) -> dict[str, Any]:
    """Same trust decision as the retrieval projection, shaped as a context fragment."""
    view = project_knowledge(db, agent_id=agent_id, knowledge_id=knowledge_id, cache=cache)
    return {
        "visible": view["visible"],
        "verified": view["verified"],
        "belief": view["belief"],
        "text": view["text"] if view["verified"] else None,
        "sync_status": view["sync_status"],
        "cognitive_status": view["cognitive_status"],
        "propagation_status": view["propagation_status"],
    }


def record_sync(db: Any, knowledge_id: str) -> dict[str, Any]:
    """Persist sync metadata. Does not promote active and does not delete the row."""
    _refuse_production(db)
    decision = assess_knowledge(db, knowledge_id, agent_id=None)
    if not decision["visible"]:
        return {"ok": False, "changed": False}
    row = _knowledge_row(db, knowledge_id)
    if row is None:
        return {"ok": False, "changed": False}
    if str(row.get("status") or "") == KnowledgeStatus.ACTIVE.value:
        return {"ok": True, "changed": False, "skipped": "active"}
    validation = dict(row.get("validation") or {})
    validation["sync_status"] = decision["sync_status"]
    validation["aggregation"] = decision["aggregation"]
    validation["claim_revisions"] = decision["revisions"]
    validation["needs_revalidation"] = not decision["verified"]
    validation["propagation_status"] = decision["propagation_status"]
    validation["revalidation_reason"] = decision["revalidation_reason"]
    validation["tms_status"] = decision["belief"] if decision["verified"] else "unknown"
    target = KnowledgeStatus.VALIDATED.value if decision["verified"] else KnowledgeStatus.PROPOSED.value
    encoded = json.dumps(validation, ensure_ascii=False, sort_keys=True)
    current = json.dumps(row.get("validation") or {}, ensure_ascii=False, sort_keys=True)
    if target == str(row.get("status") or "") and encoded == current:
        return {"ok": True, "changed": False, "sync_status": decision["sync_status"]}
    with db.transaction() as conn:
        conn.execute(
            """
            UPDATE knowledge_nodes
            SET status=?, validation_json=?, updated_at=datetime('now'), version=version+1
            WHERE id=? AND status!='active'
            """,
            (target, encoded, knowledge_id),
        )
    return {"ok": True, "changed": True, "sync_status": decision["sync_status"], "cognitive_status": target}


def record_sync_for_banks(db: Any, banks: list[str]) -> list[str]:
    changed: list[str] = []
    conn = db.connect()
    claim_ids: set[str] = set()
    for bank in banks:
        rows = conn.execute(
            "SELECT DISTINCT consumer_instance_id FROM cross_bank_dependency WHERE consumer_bank_id=?",
            (bank,),
        ).fetchall()
        claim_ids.update(str(row["consumer_instance_id"]) for row in rows)
    if not claim_ids:
        return changed
    for knowledge in KnowledgeStore(db).list(limit=200):
        cited = {str(item) for item in knowledge.get("claim_ids") or []}
        if not cited & claim_ids:
            continue
        result = record_sync(db, str(knowledge["id"]))
        if result.get("changed"):
            changed.append(str(knowledge["id"]))
    for knowledge in KnowledgeStore(db).list(limit=200):
        upstream = (knowledge.get("validation") or {}).get("upstream_knowledge") or []
        if not upstream:
            continue
        result = record_sync(db, str(knowledge["id"]))
        if result.get("changed"):
            changed.append(str(knowledge["id"]))
    return changed


def mark_retrieval_candidate(item: dict[str, Any], db: Any | None = None, agent_id: str = "") -> dict[str, Any]:
    """A hit stays a candidate until the claim or local knowledge gate says it is current."""
    item["verified"] = False
    item["currentness"] = "candidate"
    item["truth_status"] = "unverified_record"
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    knowledge_id = str(meta.get("knowledge_id") or item.get("knowledge_id") or "")
    claim_id = str(meta.get("claim_id") or "")
    bank = str(meta.get("bank_id") or "")
    if knowledge_id:
        if db is None or not agent_id:
            item["content"] = None
            item["currentness"] = "withheld"
            item["knowledge_id"] = None
            return item
        view = project_knowledge(db, agent_id=agent_id, knowledge_id=knowledge_id)
        if not view.get("verified") or not view.get("text"):
            item["content"] = None
            item["text"] = None
            item["currentness"] = "withheld"
            item["knowledge_id"] = None
            return item
        item["verified"] = True
        item["currentness"] = "current"
        item["content"] = view["text"]
        item["knowledge_id"] = knowledge_id
        return item
    if claim_id and bank:
        if db is None or not claim_selectable(db, bank, claim_id):
            item["content"] = None
            item["currentness"] = "withheld"
            return item
        item["verified"] = True
        item["currentness"] = "current"
    return item


def _evidence_is_current(db: Any, bank: str, evidence_id: str) -> bool:
    if not bank or bank == "unknown":
        return False
    row = db.connect().execute(
        """
        SELECT lifecycle, belief FROM source_head
        WHERE source_bank_id=? AND source_object_ref=?
        """,
        (bank, evidence_id),
    ).fetchone()
    if row is None:
        return False
    return str(row["lifecycle"]) == "active" and str(row["belief"]) in {"available", "in"}


def claim_selectable(db: Any, bank: str, claim_id: str) -> bool:
    """Only a current governed claim can be selected as a fact."""
    _refuse_production(db)
    if not claim_id:
        return False
    return bool(read_claim_state(db, bank, claim_id).get("verified"))


def apply_object_currentness(db: Any, env: dict[str, Any], *, agent_id: str | None) -> dict[str, Any]:
    """Stamp a cognitive object envelope from the live gate. Stored status is left in raw_status."""
    _refuse_production(db)
    if not isinstance(env, dict):
        return env
    ref = env.get("ref") if isinstance(env.get("ref"), dict) else {}
    kind = str(ref.get("kind") or "")
    object_id = str(ref.get("authority_id") or "")
    if kind not in {"Knowledge", "Claim", "Evidence"} or not object_id:
        return env
    out = dict(env)
    current = False
    if kind == "Knowledge":
        decision = assess_knowledge(db, object_id, agent_id=agent_id)
        current = bool(decision.get("visible") and decision.get("verified") and decision.get("text"))
        if not decision.get("visible"):
            out["content"] = None
            out["summary"] = None
            out["title"] = None
            out["evidence_refs"] = []
        elif current:
            out["content"] = decision.get("text")
            out["summary"] = (decision.get("text") or "")[:240] or None
    elif kind == "Claim":
        bank = str(ref.get("bank_id") or "")
        if bank and bank != "unknown":
            current = bool(read_claim_state(db, bank, object_id).get("verified"))
    else:
        current = _evidence_is_current(db, str(ref.get("bank_id") or ""), object_id)
    out["verified"] = current
    out["currentness"] = "current" if current else "withheld"
    return out


_PROJECTION_CACHE: dict[str, dict[str, Any]] = {}
_SUSPENDED_CACHE: set[str] = set()


def remember_projection(knowledge_id: str, text: str, *, verified: bool) -> None:
    """Store a projection. A later read still has to pass the live gate."""
    _PROJECTION_CACHE[str(knowledge_id)] = {"text": text, "verified": bool(verified)}


def cached_projection(db: Any, *, agent_id: str, knowledge_id: str) -> dict[str, Any]:
    """Return cached text only when the live projection is still verified."""
    key = str(knowledge_id)
    cached = _PROJECTION_CACHE.get(key)
    live = project_knowledge(db, agent_id=agent_id, knowledge_id=key)
    if not cached:
        return {"hit": False, "verified": bool(live.get("verified")), "text": live.get("text") if live.get("verified") else None}
    if not live.get("verified"):
        _SUSPENDED_CACHE.add(key)
        return {"hit": True, "verified": False, "text": None, "cache_rejected": True}
    _SUSPENDED_CACHE.discard(key)
    return {"hit": True, "verified": True, "text": live.get("text"), "cache_rejected": False}


def read_trust_metrics(db: Any) -> dict[str, Any]:
    """Counts only. Missing tables stay null. This does not open a production file by itself."""
    conn = db.connect()
    names = {str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    def _count(table: str, where: str) -> int | None:
        if table not in names:
            return None
        return int(conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}").fetchone()[0])

    return {
        "stale_dependencies": _count(
            "cross_bank_dependency",
            "dependency_status IN ('RETIRED', 'SOURCE_REVOKED', 'SOURCE_EXPIRED', 'ACCESS_UNAVAILABLE')",
        ),
        "blocked_inbox": _count("cbcc_propagation_journal", "processing_status='BLOCKED'"),
        "grant_denials": _count("agent_audit", "decision IN ('deny', 'denied')"),
        "suspended_verified_projection": len(_SUSPENDED_CACHE),
    }
