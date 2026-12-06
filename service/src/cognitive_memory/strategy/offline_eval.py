# -*- coding: utf-8 -*-
"""Offline Strategy evaluation — report only; deploy stays gated."""

from __future__ import annotations

from typing import Any

from cognitive_memory.governance.capability_gate import (
    CapabilityLockedError,
    check_capability,
    require_capability,
)
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.experience_store import ExperienceStore
from cognitive_memory.strategy.propensity import compute_overlap, compute_propensity
from cognitive_memory.strategy.strategy_store import StrategyStore


def _gate_unlocked(db: Database) -> dict[str, Any] | None:
    """Accept either BANDIT_EXPERIMENT or RL_OFFLINE_TRAINING."""
    for cap in ("BANDIT_EXPERIMENT", "RL_OFFLINE_TRAINING"):
        try:
            require_capability(db, cap)
            return {"capability": cap, "ok": True}
        except CapabilityLockedError:
            continue
    return None


def run_offline_eval(
    db: Database,
    strategy_id: str,
    *,
    persist_propensity: bool = True,
    log_result: bool = True,
) -> dict[str, Any]:
    unlocked = _gate_unlocked(db)
    if unlocked is None:
        return {
            "ok": False,
            "detail": "capability_locked",
            "required_any_of": ["BANDIT_EXPERIMENT", "RL_OFFLINE_TRAINING"],
            "gates": {
                "BANDIT_EXPERIMENT": check_capability(db, "BANDIT_EXPERIMENT"),
                "RL_OFFLINE_TRAINING": check_capability(db, "RL_OFFLINE_TRAINING"),
            },
            "note": "offline eval locked; propensity helper remains available ungated",
        }

    strategies = StrategyStore(db)
    experiences = ExperienceStore(db)
    strat = strategies.get(strategy_id)
    if not strat:
        return {"ok": False, "detail": "strategy_not_found", "strategy_id": strategy_id}

    logs = strategies.list_logs(strategy_id, limit=500)
    exp_ids = [lg["experience_id"] for lg in logs if lg.get("experience_id")]
    exps: list[dict[str, Any]] = []
    for eid in exp_ids:
        row = experiences.get(str(eid))
        if row:
            exps.append(row)
    # If no linked experiences, fall back to recent bank samples (material only)
    if not exps:
        exps = experiences.list(limit=100)

    prop = compute_propensity(exps, strategy_scope=strat.get("scope") or {})
    from cognitive_memory.strategy.evaluation import evaluate_policy
    by_id = {exp["id"]: exp for exp in exps}
    evaluation_rows = []
    for log in logs:
        if log.get("decision") == "offline_eval":
            continue
        detail = log.get("detail") or {}
        exp = by_id.get(log.get("experience_id")) or {}
        evaluation_rows.append({
            **detail, "propensity":log.get("propensity"),
            "reward":exp.get("reward", (exp.get("outcome") or {}).get("reward")),
        })
    evaluation = evaluate_policy(evaluation_rows)
    pairwise: list[dict[str, Any]] = []
    for i in range(min(len(exps), 10)):
        for j in range(i + 1, min(len(exps), 10)):
            ov = compute_overlap(exps[i].get("context"), exps[j].get("context"))
            pairwise.append(
                {
                    "a": exps[i]["id"],
                    "b": exps[j]["id"],
                    "overlap": ov["overlap"],
                }
            )

    if persist_propensity:
        strategies.update_propensity(
            strategy_id,
            {
                "score": prop["propensity_score"],
                "mean_reward": prop["mean_reward"],
                "success_rate": prop["success_rate"],
                "mean_scope_overlap": prop["mean_scope_overlap"],
                "n": prop["n"],
                "eval_capability": unlocked["capability"],
            },
        )

    if log_result:
        strategies.log(
            strategy_id,
            decision="offline_eval",
            outcome="report",
            propensity=None,
            overlap=prop.get("mean_scope_overlap"),
            detail={"n": prop["n"], "pairwise_n": len(pairwise)},
        )

    return {
        "ok": True,
        "strategy_id": strategy_id,
        "status_unchanged": strat["status"],
        "gate": unlocked,
        "propensity": prop,
        "evaluation": evaluation,
        "status": evaluation["status"],
        "pairwise_overlap_sample": pairwise[:20],
        "deploy": {
            "allowed": False,
            "detail": "use /strategy/activate with RL_POLICY_DEPLOYMENT",
        },
        "note": "evaluation only — does not set status=active",
    }


def run_work_offline_eval(db, *, bank, artifact_id, experiment, target, graph, as_of):
    """Review causal assumptions against scoped stored references before estimating."""
    from cognitive_memory.cognition.causal_review import CausalHypothesis, review_causality
    from cognitive_memory.cognition.learning_preview import read_snapshot
    from cognitive_memory.strategy.policy_deployment import load, reminder_authorized
    from cognitive_memory.strategy.work_experience import evaluate_work

    with read_snapshot(db) as conn:
        row, state, artifact = load(conn, artifact_id)
        ir = artifact.body.ir
        scope = ir.scope()
        if row["bank_id"] != bank:
            return {"status": "insufficient", "reason": "scope_unavailable", "deploy_allowed": False}
        if graph is None:
            return {"status": "insufficient", "reason": "causal_review_required", "deploy_allowed": False}

        def recheck():
            return bool(state["deployment"] and reminder_authorized(conn, scope, state["deployment"]))

        def visible(ref):
            if ref == artifact_id:
                return True
            if ref == experiment:
                return conn.execute(
                    """SELECT 1 FROM cognition_runs WHERE id GLOB 'wpchoice_*' AND bank_id=?
                       AND json_extract(body_json,'$.experiment')=? LIMIT 1""", (bank, experiment),
                ).fetchone() is not None
            evidence = conn.execute(
                """SELECT 1 FROM evidences WHERE bank_id=? AND id=? AND validation_state NOT IN
                   ('revoked','invalid','invalidated','expired','rejected')""", (bank, ref),
            ).fetchone()
            if evidence:
                return True
            return conn.execute(
                """SELECT 1 FROM cognition_runs WHERE id=? AND bank_id=? AND id GLOB 'wpchoice_*'
                   UNION ALL SELECT 1 FROM execution_actions WHERE proposal_id=? AND bank_id=?
                     AND capability='wp07.effect' AND phase='effect_observed' LIMIT 1""", (ref, bank, ref, bank),
            ).fetchone() is not None

        hypothesis = CausalHypothesis(
            scope=scope, ref=artifact_id, experiment_ref=experiment,
            parents={key: frozenset(value) for key, value in graph["parents"].items()},
            treatment=graph["treatment"], outcome=graph["outcome"], adjustment=frozenset(graph["adjustment"]),
            observed=frozenset(graph["observed"]), assumptions=tuple(graph["assumptions"]),
            support_refs=tuple(graph["support_refs"]), counter_refs=tuple(graph["counter_refs"]),
            counterfactual_assumption=graph["counterfactual_assumption"],
        )
        review = review_causality(hypothesis, scope=scope, max_nodes=32, visible=visible, recheck=recheck)
        if review is None:
            return {"status": "insufficient", "reason": "review_scope_or_sources_unavailable", "deploy_allowed": False}
        return evaluate_work(db, bank=bank, experiment=experiment, review=review, scope=scope, target=target,
                             strategy_version=ir.policy_version, as_of=as_of, visible=visible, recheck=recheck)
