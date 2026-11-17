# -*- coding: utf-8 -*-
"""Cross-bank consistency gate.

Trust Client decides whether this isolated run may proceed.
TMS and the existing federation events decide claim belief.
This module does not write a claim belief by itself, and it does not
treat a local trust decision as the truth of a claim.
"""
from __future__ import annotations

import json
from typing import Any

from cognitive_memory.cbcc_federation import (
    FederationError,
    _refuse_production,
    evaluate_claim,
    get_dependency,
    process_bank,
    read_claim_state,
    release_blocked_event,
)
from cognitive_memory.knowledge.models import KnowledgeStatus
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.tms.engine import TruthMaintenanceEngine
from cognitive_memory.storage.trust_client_api import TRUSTED
from cognitive_memory.storage.trust_decision import (
    FRESHNESS_REQUIRED,
    HIGH_ASSURANCE,
    LOCAL_VERIFIED,
)


class AnswerCache:
    """Process-local retrieval cache. A newer propagation generation invalidates it."""

    def __init__(self) -> None:
        self._rows: dict[tuple[str, str], tuple[int, dict[str, Any]]] = {}

    def put(self, bank: str, claim_id: str, generation: int, payload: dict[str, Any]) -> None:
        self._rows[(bank, claim_id)] = (int(generation), dict(payload))

    def get(self, bank: str, claim_id: str, generation: int) -> dict[str, Any] | None:
        row = self._rows.get((bank, claim_id))
        if row is None or row[0] != int(generation):
            return None
        return dict(row[1])


def trust_decision(client: Any, policy: str):
    if policy == HIGH_ASSURANCE:
        return client.decide("high_assurance", requested=policy)
    if policy == FRESHNESS_REQUIRED:
        return client.decide("high_risk", requested=policy)
    if policy == LOCAL_VERIFIED:
        return client.decide("status", requested=policy)
    return client.decide("status", requested=policy)


def _journal(db: Any) -> None:
    _refuse_production(db)
    with db.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cbcc_propagation_journal (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              event_id TEXT,
              source_bank TEXT,
              affected_object TEXT,
              source_version INTEGER,
              dependency_revision INTEGER,
              processing_status TEXT,
              retry_count INTEGER,
              propagation_result TEXT
            )
            """
        )


def _record(db: Any, **row: Any) -> None:
    _journal(db)
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO cbcc_propagation_journal(
              event_id, source_bank, affected_object, source_version, dependency_revision,
              processing_status, retry_count, propagation_result
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row.get("event_id") or "",
                row.get("source_bank") or "",
                row.get("affected_object") or "",
                int(row.get("source_version") or 0),
                int(row.get("dependency_revision") or 0),
                row.get("processing_status") or "pending",
                int(row.get("retry_count") or 0),
                row.get("propagation_result") or "",
            ),
        )


def grant_expired(db: Any, agent_id: str, now: str) -> bool:
    row = db.connect().execute(
        """
        SELECT expires_at, revoked_at FROM agent_grants
        WHERE agent_id=? ORDER BY created_at DESC LIMIT 1
        """,
        (agent_id,),
    ).fetchone()
    if row is None or row["revoked_at"]:
        return True
    expires = str(row["expires_at"] or "")
    return bool(expires) and expires <= now


def propagate(
    db: Any,
    banks: list[str],
    *,
    client: Any,
    policy: str = LOCAL_VERIFIED,
    requested: str | None = None,
    agent_id: str = "",
    now: str = "",
    cache: AnswerCache | None = None,
    generation: int = 0,
) -> dict[str, Any]:
    """Run the existing bank processor unless trust or grant expiry says no."""
    _refuse_production(db)
    if requested is not None and requested != policy:
        operation = "status"
        if policy == FRESHNESS_REQUIRED:
            operation = "high_risk"
        elif policy == HIGH_ASSURANCE:
            operation = "high_assurance"
        decision = client.decide(operation, requested=requested)
    else:
        decision = trust_decision(client, policy)
    if not decision.allowed or decision.status != TRUSTED:
        _record(
            db,
            processing_status="failed",
            propagation_result="trust_refused",
            affected_object=",".join(banks),
        )
        return {
            "applied": False,
            "reason": list(decision.reason_codes),
            "decision": decision.as_dict(),
            "generation": generation,
        }
    if agent_id and now and grant_expired(db, agent_id, now):
        _record(
            db,
            processing_status="human_required",
            propagation_result="grant_expired",
            affected_object=agent_id,
        )
        return {"applied": False, "reason": ["grant_expired"], "generation": generation}
    _record(db, processing_status="propagating", affected_object=",".join(banks), propagation_result="started")
    results = {}
    applied: list[str] = []
    for bank in banks:
        try:
            results[bank] = process_bank(db, bank)
        except FederationError as exc:
            results[bank] = {"ok": False, "error": str(exc)}
            _record(db, source_bank=bank, processing_status="failed", propagation_result=str(exc), retry_count=1)
            continue
        applied.extend(results[bank].get("applied") or [])
    _follow_knowledge(db, banks)
    if cache is not None:
        generation += 1
        for bank in banks:
            for claim_id in _claims(db, bank):
                cache.put(bank, claim_id, generation, {"stale": True})
    for event_id in applied:
        row = db.connect().execute("SELECT payload_json FROM events WHERE event_id=?", (event_id,)).fetchone()
        payload = json.loads(row["payload_json"]) if row else {}
        _record(
            db,
            event_id=event_id,
            source_bank=str(payload.get("source_bank_id") or ""),
            affected_object=str(payload.get("source_object_ref") or ""),
            source_version=int(payload.get("source_revision") or 0),
            dependency_revision=int(payload.get("source_revision") or 0),
            processing_status="synced",
            propagation_result="applied",
        )
    return {"applied": True, "results": results, "generation": generation, "decision": decision.as_dict()}


def _claims(db: Any, bank: str) -> list[str]:
    rows = db.connect().execute(
        "SELECT DISTINCT consumer_instance_id FROM cross_bank_dependency WHERE consumer_bank_id=?",
        (bank,),
    ).fetchall()
    return [str(row["consumer_instance_id"]) for row in rows]


def _follow_knowledge(db: Any, banks: list[str]) -> list[str]:
    """Map a committed TMS belief onto knowledge. A pending propagation stays proposed."""
    store = KnowledgeStore(db)
    changed: list[str] = []
    conn = db.connect()
    for bank in banks:
        for claim_id in _claims(db, bank):
            state = read_claim_state(db, bank, claim_id)
            if not state["verified"]:
                target = KnowledgeStatus.PROPOSED.value
                reason = "propagation_pending" if state["propagation_status"] != "synced" else "tms_unknown"
                status = str(state["current_belief"] or state["stored_belief"] or "unknown")
            else:
                status = str(state["current_belief"] or "unknown")
                target = KnowledgeStatus.VALIDATED.value if status == "in" else KnowledgeStatus.PROPOSED.value
                reason = "tms_in" if status == "in" else "tms_out" if status == "out" else "tms_unknown"
            rows = conn.execute("SELECT id, claim_ids_json FROM knowledge_nodes").fetchall()
            for row in rows:
                try:
                    cited = set(json.loads(row["claim_ids_json"] or "[]"))
                except json.JSONDecodeError:
                    cited = set()
                if claim_id not in cited:
                    continue
                current = store.get(str(row["id"]))
                validation = dict((current or {}).get("validation") or {})
                validation["needs_revalidation"] = status != "in" or not state["verified"]
                validation["tms_status"] = status
                validation["propagation_status"] = state["propagation_status"]
                validation["revalidation_reason"] = reason
                if str((current or {}).get("status") or "") == "active":
                    continue
                with db.transaction() as tx:
                    tx.execute(
                        """
                        UPDATE knowledge_nodes
                        SET status=?, validation_json=?, updated_at=datetime('now'), version=version+1
                        WHERE id=?
                        """,
                        (target, json.dumps(validation, ensure_ascii=False, sort_keys=True), row["id"]),
                    )
                changed.append(str(row["id"]))
    return changed


def project(
    db: Any,
    *,
    agent_id: str,
    bank: str,
    claim_id: str,
    cache: AnswerCache | None = None,
    generation: int = 0,
    derived_only: bool = False,
) -> dict[str, Any]:
    """Return a bank-scoped answer. Denied callers get the same shape as a missing claim."""
    _refuse_production(db)
    hidden = {"visible": False, "belief": None, "body": None, "evidence_id": None}
    try:
        deps = db.connect().execute(
            """
            SELECT dependency_id FROM cross_bank_dependency
            WHERE consumer_bank_id=? AND consumer_instance_id=?
            """,
            (bank, claim_id),
        ).fetchall()
        if not deps:
            return hidden
        get_dependency(db, str(deps[0]["dependency_id"]), agent_id=agent_id, admin=False)
    except FederationError:
        return hidden
    if cache is not None:
        cached = cache.get(bank, claim_id, generation)
        if cached and cached.get("stale"):
            cached = None
        elif cached and not derived_only:
            return {"visible": True, "cached": True, **cached}
    belief_row = read_claim_state(db, bank, claim_id)
    if not belief_row["verified"] and belief_row["propagation_status"] != "synced":
        return {
            "visible": True,
            "belief": None,
            "stored_belief": belief_row["stored_belief"],
            "propagation_status": belief_row["propagation_status"],
            "body": None,
            "evidence_id": None,
            "cached": False,
        }
    answer = {
        "visible": True,
        "belief": belief_row["current_belief"],
        "stored_belief": belief_row["stored_belief"],
        "propagation_status": belief_row["propagation_status"],
        "body": None,
        "evidence_id": None,
        "cached": False,
    }
    if derived_only or not _source_readable(db, agent_id, bank, claim_id) or answer["belief"] != "in":
        return answer
    body, evidence_id = _evidence_body(db, bank, claim_id)
    answer["body"] = body
    answer["evidence_id"] = evidence_id
    return answer


def _source_readable(db: Any, agent_id: str, bank: str, claim_id: str) -> bool:
    grant = db.connect().execute(
        """
        SELECT banks_json FROM agent_grants
        WHERE agent_id=? AND revoked_at IS NULL
        ORDER BY created_at DESC LIMIT 1
        """,
        (agent_id,),
    ).fetchone()
    banks = json.loads(grant["banks_json"]) if grant else []
    rows = db.connect().execute(
        """
        SELECT source_bank_id FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=?
        """,
        (bank, claim_id),
    ).fetchall()
    return bool(rows) and all(str(row["source_bank_id"]) in banks for row in rows)


def _evidence_body(db: Any, bank: str, claim_id: str) -> tuple[str | None, str | None]:
    row = db.connect().execute(
        """
        SELECT source_object_ref FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=? AND source_object_type='evidence'
        ORDER BY dependency_id LIMIT 1
        """,
        (bank, claim_id),
    ).fetchone()
    if row is None:
        return None, None
    evidence = db.connect().execute(
        "SELECT metadata_json FROM evidences WHERE id=?",
        (row["source_object_ref"],),
    ).fetchone()
    if evidence is None:
        return None, str(row["source_object_ref"])
    try:
        meta = json.loads(evidence["metadata_json"] or "{}")
    except json.JSONDecodeError:
        meta = {}
    return meta.get("summary"), str(row["source_object_ref"])


def cycle_result(db: Any, claim_ids: list[str]) -> dict[str, Any]:
    """Load claim-to-claim edges into the existing TMS and propagate once."""
    _refuse_production(db)
    engine = TruthMaintenanceEngine(max_nodes=max(8, len(claim_ids) + 2))
    conn = db.connect()
    for claim_id in claim_ids:
        rows = conn.execute(
            "SELECT source_object_ref, source_object_type FROM cross_bank_dependency WHERE consumer_instance_id=?",
            (claim_id,),
        ).fetchall()
        premises = [
            str(row["source_object_ref"])
            for row in rows
            if str(row["source_object_type"]) == "claim" and str(row["source_object_ref"]) in claim_ids
        ]
        if premises:
            engine.add_justification(claim_id, premises, kind="support", reason="cycle")
    result = engine.propagate(claim_ids)
    statuses = {claim_id: engine.belief(claim_id).status.value for claim_id in claim_ids}
    return {
        "statuses": statuses,
        "scc_unknown": list(result.scc_unknown),
        "budget_exhausted": result.budget_exhausted,
        "reason_codes": list(result.reason_codes),
    }


def authorize_reprocess(
    db: Any,
    *,
    operator_id: str,
    consumer_bank_id: str,
    event_id: str,
    reason: str,
    expected_processed_at: str,
    expected_source_revision: int,
    client: Any,
    policy: str = LOCAL_VERIFIED,
) -> dict[str, Any]:
    """Authorize another process_bank pass. The TMS result is not chosen here."""
    decision = trust_decision(client, policy)
    return release_blocked_event(
        db,
        operator_id=operator_id,
        consumer_bank_id=consumer_bank_id,
        event_id=event_id,
        reason=reason,
        expected_processed_at=expected_processed_at,
        expected_source_revision=expected_source_revision,
        decision=decision,
    )


def replay_event(db: Any, event_id: str, consumer_bank_id: str) -> dict[str, Any]:
    """Drop one inbox mark and let the existing processor read the stored event again."""
    _refuse_production(db)
    with db.transaction() as conn:
        conn.execute(
            "DELETE FROM federation_inbox WHERE event_id=? AND consumer_bank_id=?",
            (event_id, consumer_bank_id),
        )
    return process_bank(db, consumer_bank_id)


def budget_evaluation(db: Any, bank: str, claim_id: str) -> dict[str, Any]:
    return evaluate_claim(
        db,
        claim_id,
        home_bank_id=bank,
        reason="manual",
        expected_revision=None,
        idempotency_key="budget:" + bank + ":" + claim_id,
        budget_leaves=0,
        timeout_ms=1000,
    )
