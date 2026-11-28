"""Register a prediction before its observation, then score and schedule within a budget.

Records stay in the caller's store. This module does not open the live bank and
does not copy a prediction probability onto a claim.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

_STAGES = ("parse", "group", "direct_evidence", "prior_context", "output")
_LIGHT_STAGES = ("group", "output")


def _now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current


def register_prediction(spec: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """Persist the prediction fields before any later observation exists."""
    moment = _now(now)
    metric = str(spec.get("metric") or "")
    if not metric:
        raise ValueError("metric is required before the outcome")
    return {
        "prediction_id": str(spec.get("prediction_id") or uuid4()),
        "registered_at": moment.isoformat(),
        "target": spec.get("target"),
        "expected": spec.get("expected"),
        "probability": spec.get("probability"),
        "metric": metric,
        "calibration_version": spec.get("calibration_version"),
        "claim_confidence": None,
        "sealed": True,
    }


def persist_prediction(path: str | Path, prediction: dict[str, Any]) -> dict[str, Any]:
    """Write the sealed prediction before an observation. A second write cannot change it."""
    target = Path(path)
    if target.exists():
        stored = json.loads(target.read_text(encoding="utf-8"))
        changed = [
            key for key in ("probability", "expected", "metric", "registered_at", "claim_confidence")
            if stored.get(key) != prediction.get(key)
        ]
        if changed:
            return {"ok": False, "detail": "prediction_sealed", "fields": changed, "prediction": stored}
        return {"ok": True, "idempotent": True, "prediction": stored}
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(prediction, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "idempotent": False, "prediction": dict(prediction)}


def record_observation(prediction: dict[str, Any], observation: dict[str, Any]) -> dict[str, Any]:
    """Attach an outcome. The registered prediction fields stay unchanged."""
    sealed = (
        "probability",
        "expected",
        "metric",
        "calibration_version",
        "registered_at",
        "claim_confidence",
    )
    changed = [key for key in sealed if key in observation and observation[key] != prediction.get(key)]
    if changed:
        return {"ok": False, "detail": "prediction_sealed", "fields": changed, "prediction": dict(prediction)}
    observed_at = str(observation.get("observed_at") or "")
    if observed_at and observed_at < str(prediction["registered_at"]):
        return {"ok": False, "detail": "observation_before_prediction", "prediction": dict(prediction)}
    return {
        "ok": True,
        "prediction": dict(prediction),
        "observation": {
            "observation_id": str(observation.get("observation_id") or uuid4()),
            "observed_at": observed_at,
            "value": observation.get("value"),
            "evidence_refs": list(observation.get("evidence_refs") or []),
        },
    }


def score_error(prediction: dict[str, Any], outcome: dict[str, Any]) -> dict[str, Any]:
    """Score with the metric registered on the prediction. Missing items are masked."""
    metric = prediction["metric"]
    if outcome.get("metric") not in (None, metric):
        return {"ok": False, "detail": "metric_not_registered", "metric": metric}
    present = outcome.get("value")
    missing = present is None
    error = None if missing else abs(float(prediction.get("probability") or 0) - float(present))
    severe = (not missing) and error is not None and error >= float(outcome.get("severe_at") or 0.5)
    return {
        "ok": True,
        "metric": metric,
        "calibration_version": prediction.get("calibration_version"),
        "error": error,
        "missing_mask": [prediction.get("target")] if missing else [],
        "severe": severe,
        "claim_confidence": None,
    }


def enqueue_outcome(prediction: dict[str, Any], error: dict[str, Any], *, threshold: float = 0.5) -> dict[str, Any]:
    """Queue a severe error and compare it with the next sealed prediction."""
    decision = decide_rerun(prediction, error)
    if not decision.get("ok"):
        return decision
    nxt = decision.get("next_prediction")
    queued = bool(error.get("severe")) and float(error.get("error") or 0) >= threshold
    return {
        "ok": True,
        "queued": queued,
        "threshold": threshold,
        "prediction_unchanged": True,
        "previous_probability": prediction.get("probability"),
        "next_prediction": nxt,
        "compared": nxt is not None and nxt.get("probability") == prediction.get("probability"),
        "stages": decision.get("stages"),
    }


def decide_rerun(prediction: dict[str, Any], error: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any]:
    """A light error reruns two stages. A severe error reruns all five and registers the next prediction."""
    if not error.get("ok"):
        return {"ok": False, "detail": error.get("detail"), "prediction": dict(prediction)}
    severe = bool(error.get("severe"))
    stages = list(_STAGES if severe else _LIGHT_STAGES)
    nxt = None
    if severe:
        nxt = register_prediction(
            {
                "target": prediction.get("target"),
                "expected": prediction.get("expected"),
                "probability": prediction.get("probability"),
                "metric": prediction["metric"],
                "calibration_version": prediction.get("calibration_version"),
            },
            now=now,
        )
    return {
        "ok": True,
        "full_rerun": severe,
        "stages": stages,
        "prediction": dict(prediction),
        "next_prediction": nxt,
    }


def run_until_budget(
    steps: list[dict[str, Any]],
    *,
    max_runs: int,
    deadline: datetime,
    token_budget: int,
    tool_budget: int,
    evidence_refs: list[str],
    now: datetime | None = None,
) -> dict[str, Any]:
    """Stop when any one limit is reached and keep the evidence refs."""
    moment = _now(now)
    done: list[dict[str, Any]] = []
    tokens = 0
    tools = 0
    reason = None
    if moment >= _now(deadline):
        reason = "deadline"
    for step in steps:
        if reason:
            break
        if len(done) >= max_runs:
            reason = "max_runs"
            break
        tokens += int(step.get("tokens") or 0)
        tools += int(step.get("tools") or 0)
        if tokens > token_budget:
            reason = "token"
            break
        if tools > tool_budget:
            reason = "tool"
            break
        done.append(dict(step))
    return {
        "stopped": reason is not None,
        "reason": reason,
        "completed": done,
        "evidence_refs": list(evidence_refs),
    }


def dequeue(tasks: list[dict[str, Any]], *, now: datetime | None = None) -> dict[str, Any]:
    """Order by urgency, novelty, and aging. Familiarity is a cost, not a preference. One starved task is kept."""
    moment = _now(now)
    ranked = []
    for task in tasks:
        age = max(0.0, (moment - _now(task.get("waiting_since"))).total_seconds())
        score = (
            float(task.get("urgency") or 0)
            + float(task.get("novelty") or 0)
            + age / 60.0
            - float(task.get("familiarity") or 0)
        )
        ranked.append((score, dict(task)))
    ranked.sort(key=lambda item: item[0], reverse=True)
    selected = [task for _score, task in ranked]
    starved = [
        task
        for task in tasks
        if float(task.get("urgency") or 0) <= 0 and (moment - _now(task.get("waiting_since"))).total_seconds() >= 60
    ]
    reserved = None
    if starved and selected and selected[0].get("task_id") != starved[0].get("task_id"):
        reserved = dict(starved[0])
        selected = [reserved] + [task for task in selected if task.get("task_id") != reserved.get("task_id")]
    return {
        "order": [task.get("task_id") for task in selected],
        "reserved_for_starvation": None if reserved is None else reserved.get("task_id"),
        "familiarity_is_preference": False,
    }


def record_ledger(entry: dict[str, Any]) -> dict[str, Any]:
    """Allocated and consumed stay separate. An estimate is not a hard cap."""
    state = str(entry.get("state") or "open")
    if state not in {"open", "cancelled", "resumed"}:
        state = "open"
    return {
        "allocated": entry.get("allocated"),
        "consumed": entry.get("consumed"),
        "estimated": entry.get("estimated"),
        "hard_cap_from_estimate": False,
        "state": state,
    }


def fast_path(request: dict[str, Any]) -> dict[str, Any]:
    """Skip full MATCH only after permission, source, and counterevidence are checked."""
    checks = {
        "permission": bool(request.get("permission")),
        "source": bool(request.get("source_ref")),
        "counterevidence_checked": "counterevidence" in request,
    }
    upgrade = bool(request.get("high_impact")) or bool(request.get("counterevidence"))
    if not all(checks.values()):
        return {"ok": False, "detail": "fast_path_checks_missing", "checks": checks, "path": "full"}
    path = "full" if upgrade else "fast"
    return {
        "ok": True,
        "path": path,
        "bypass_match": path == "fast",
        "checks": checks,
        "upgrade_reason": "high_impact_or_counterevidence" if upgrade else None,
    }
