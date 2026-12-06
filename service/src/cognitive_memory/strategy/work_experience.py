"""WCD work experience derived from durable choices and confirmed Core effects."""
from datetime import datetime, timedelta
import json
from secrets import randbelow

from cognitive_memory.cognition.attributed_feedback import map_execution_to_task_feedback
from cognitive_memory.cognition.causal_review import LoggedDecision, evaluate_delayed_policy
from cognitive_memory.cognition.execution_receipts import ExecutionReceiptStore, POLICY_EFFECT_CAPABILITY
from cognitive_memory.cognition.profile_scope import absolute_time
from cognitive_memory.governance.write_permits import PermitError
from cognitive_memory.strategy.experience_store import ExperienceStore
from cognitive_memory.strategy.policy_compiler import canonical, digest
from cognitive_memory.strategy.policy_deployment import load, now, reminder_authorized
from cognitive_memory.strategy.propensity import logged_selection


def choose(db, *, bank, experiment, decision_key, weights, maturity_seconds, clock=now, draw=randbelow):
    if not 1 <= len(weights) <= 32 or not 1 <= maturity_seconds <= 86400:
        raise ValueError("invalid_choice_bounds")
    key = "wpchoice_" + digest([bank, experiment, decision_key])
    signature = digest([weights, maturity_seconds])
    with db.transaction() as conn:
        old = conn.execute("SELECT body_json FROM cognition_runs WHERE id=? AND bank_id=?", (key, bank)).fetchone()
        if old:
            prior = json.loads(old[0])
            if prior["signature"] != signature:
                raise ValueError("choice_idempotency_conflict")
            return {**prior["selection"], "choice_id": key, "replayed": True}
        if any(not target.startswith("wpir_") for target in weights):
            raise ValueError("invalid_choice_alternative")
        scoped = [load(conn, target)[1:] for target in weights]
        at = absolute_time(clock())
        models = [artifact.body.ir for _, artifact in scoped]
        ir = models[0]
        if (ir.bank_id != bank or any(
            state["phase"] != "deployed" or not artifact.body.effect_manifest or at >= artifact.body.ir.valid_until
            or not reminder_authorized(conn, artifact.body.ir.scope(), state["deployment"])
            for state, artifact in scoped
        ) or any((row.scope(), row.goal, row.success_criteria, row.hard_constraints, row.policy_version)
                 != (ir.scope(), ir.goal, ir.success_criteria, ir.hard_constraints, ir.policy_version) for row in models)):
            raise ValueError("choice_alternatives_not_comparable")
        labels = dict(zip(weights, (item.policy_id for item in models)))
        if len(set(labels.values())) != len(labels):
            raise ValueError("choice_policy_labels_must_be_unique")
        outcome = logged_selection(weights, draw)
        doc = {"format": "wp07.choice.v1", "selection": outcome, "signature": signature,
               "experiment": experiment, "version": ir.policy_version, "maturity": (at + timedelta(seconds=maturity_seconds)).isoformat(),
               "experience_id": None, "labels": labels}
        conn.execute("INSERT INTO cognition_runs(id,bank_id,body_json,created_at) VALUES(?,?,?,?)",
                     (key, bank, canonical(doc), at.isoformat()))
    return {**outcome, "choice_id": key, "replayed": False}


def _verified_receipts(db, conn, state, artifact_id, bank):
    executed = state.get("execution") or {}
    receipts = []
    store = ExecutionReceiptStore(db)
    for item in executed.get("effects") or []:
        action = store.get_action(item["receipt_id"])
        if (action.get("capability") != POLICY_EFFECT_CAPABILITY or action["bank_id"] != bank
                or action["payload"] != {"artifact_id": artifact_id, "effect_id": item["effect_id"],
                                         "operation": item["operation"], "evidence_id": item["evidence_id"]}
                or action["receipt"].get("receipt_source") != "wp07_core"
                or action["distinctions"]["execution_success"] is not True):
            return ()
        if item["operation"] == "checkpoint.create":
            present = conn.execute("SELECT 1 FROM cognition_runs WHERE id=? AND bank_id=? AND parent_id=?",
                                   (item["evidence_id"], bank, artifact_id)).fetchone()
        else:
            present = conn.execute(
                """SELECT 1 FROM tasks WHERE id=? AND task_type='wp07.reminder'
                   AND json_extract(payload_json,'$.scope.bank')=?
                   AND json_extract(payload_json,'$.artifact_id')=?""", (item["evidence_id"], bank, artifact_id),
            ).fetchone()
        if not present:
            return ()
        receipts.append(action)
    return tuple(receipts)


def attribute(db, *, bank, choice_id, clock=now):
    """Credit verified effects after maturity, without treating denials/unknowns as failures."""
    if not choice_id.startswith("wpchoice_"):
        raise ValueError("choice_unavailable")
    at = absolute_time(clock())
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM cognition_runs WHERE id=? AND bank_id=?", (choice_id, bank)).fetchone()
        if row is None:
            raise ValueError("choice_unavailable")
        choice = json.loads(row["body_json"])
        if choice["experience_id"]:
            return {"status": "credited", "experience_id": choice["experience_id"], "confidence_delta": 0, "replayed": True}
        if at < datetime.fromisoformat(choice["maturity"]):
            return {"status": "feedback_not_mature", "confidence_delta": 0}
        target = choice["selection"]["selected_action"]
        _, state, art = load(conn, target)
        if state["phase"] != "executed":
            return {"status": "outcome_unknown", "confidence_delta": 0}
        execution = state["execution"]
        if execution["choice_id"] != choice_id:
            return {"status": "execution_not_bound_to_choice", "confidence_delta": 0}
        if not reminder_authorized(conn, art.body.ir.scope(), execution["binding"]):
            return {"status": "effect_scope_withdrawn", "confidence_delta": 0}
        when = execution["binding"]["at"]
        if datetime.fromisoformat(when) < datetime.fromisoformat(row["created_at"]):
            return {"status": "execution_predates_decision", "confidence_delta": 0}
        receipts = _verified_receipts(db, conn, state, target, bank)
        if not receipts:
            return {"status": "effect_unverified", "confidence_delta": 0}
        request_id = execution["request_id"]
        trace = conn.execute(
            """SELECT metadata_json FROM usage_ledger_entries WHERE correlation_id=? AND provider='u3_runtime'
               AND phase='receipt' AND json_extract(metadata_json,'$.trace.stage') IN ('request','tool')
               ORDER BY created_at LIMIT 1""", (request_id,),
        ).fetchone()
        if not trace:
            return {"status": "request_denominator_missing", "confidence_delta": 0}
        cost = json.loads(trace["metadata_json"])
        refs = [receipt["proposal_id"] for receipt in receipts]
        # Bind one observed outcome to at most one decision, irrespective of caller keys.
        found = conn.execute(
            """SELECT id FROM experiences WHERE bank_id=? AND source='wp07_verified'
               AND json_extract(context_json,'$.artifact_id')=? LIMIT 1""", (bank, target),
        ).fetchone()
        if found:
            return {"status": "effect_credit_already_assigned", "confidence_delta": 0}
        feedback = map_execution_to_task_feedback(outcome="success", attribution_evidence=refs)
        record = ExperienceStore(db).create(
            context={"choice_id": choice_id, "artifact_id": target, "experiment": choice["experiment"],
                     "wp08": cost, "outcome_at": when, "credit_at": at.isoformat()},
            action=choice["selection"],
            outcome={"scope": "manifest_effects_only", "success": True, "feedback": feedback},
            reward=1.0, bank_id=bank, source="wp07_verified",
        )
        choice["experience_id"] = record["id"]
        conn.execute("UPDATE cognition_runs SET body_json=?,revision=revision+1 WHERE id=?", (canonical(choice), choice_id))
        return {"status": "credited", "experience_id": record["id"], "confidence_delta": 0,
                "request_evaluated": cost["trace"]["evaluated"], "receipt_count": len(refs)}


def evaluate_work(db, *, bank, experiment, review, scope, target, strategy_version, as_of, visible, recheck):
    """Estimate only a complete, scoped cohort of mature, receipt-backed decisions."""
    if scope.bank != bank or review is None:
        return {"status": "insufficient", "reason": "causal_review_required", "deploy_allowed": False}
    if not recheck():
        return None
    with db.exclusive() as conn:
        rows = conn.execute(
            """SELECT * FROM cognition_runs WHERE bank_id=? AND id GLOB 'wpchoice_*'
               AND json_extract(body_json,'$.experiment')=?
               AND json_extract(body_json,'$.version')=? LIMIT 501""", (bank, experiment, strategy_version),
        ).fetchall()
        if len(rows) > 500:
            return {"status": "insufficient", "reason": "scan_limit", "deploy_allowed": False}
        expected, cohort = set(), []
        for row in rows:
            state = json.loads(row["body_json"])
            fact = state["selection"]
            _, policy, artifact = load(conn, fact["selected_action"])
            if artifact.body.ir.scope() != scope:
                continue
            maturity = datetime.fromisoformat(state["maturity"])
            recorded = datetime.fromisoformat(row["created_at"])
            if recorded > as_of or maturity > as_of:
                continue
            identifier = row["id"]
            expected.add(identifier)
            if not state["experience_id"]:
                continue
            stored = conn.execute("SELECT * FROM experiences WHERE id=? AND bank_id=? AND source='wp07_verified'",
                                  (state["experience_id"], bank)).fetchone()
            if stored is None:
                continue
            experience = ExperienceStore._row(stored)
            if policy["execution"] is None or not reminder_authorized(conn, scope, policy["execution"]["binding"]):
                continue
            receipts = _verified_receipts(db, conn, policy, fact["selected_action"], bank)
            if not receipts:
                continue
            sources = tuple(receipt["proposal_id"] for receipt in receipts)
            context = experience["context"]
            cohort.append(LoggedDecision(
                scope, identifier, identifier, strategy_version, experiment,
                recorded, recorded, maturity, datetime.fromisoformat(context["outcome_at"]),
                datetime.fromisoformat(context["credit_at"]), sources, True, state["labels"][fact["selected_action"]],
                {state["labels"][action]: p for action, p in fact["behavior_policy"].items()},
                experience["reward"], fact.get("propensity"),
            ))
    return evaluate_delayed_policy(
        cohort, review=review, scope=scope, strategy_version=strategy_version, as_of=as_of, target=target,
        visible=visible, recheck=recheck, scan_limit=500, min_samples=30, min_effective_samples=5,
        min_propensity=.01, expected_mature_origins=frozenset(expected),
    )
