"""State, profile hypotheses, and self-model candidates.

Big5 axes are engineering fields. An unknown axis stays null. A single sentence
does not become a stable personality, and familiarity does not become a preference.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

SOURCES = ("user_explicit", "runtime_observed", "persona_simulated", "inferred")
AXES = ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")


def _now(value: datetime | None) -> datetime:
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        return current.replace(tzinfo=timezone.utc)
    return current


def record_state(
    body: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    source = str(body.get("source") or "")
    if source not in SOURCES:
        raise ValueError("state source must be user_explicit, runtime_observed, persona_simulated, or inferred")
    moment = _now(now)
    expires_at = body.get("expires_at")
    return {
        "state_id": str(body.get("state_id") or uuid4()),
        "source": source,
        "subject": body.get("subject"),
        "value": body.get("value"),
        "expires_at": None if expires_at is None else _now(expires_at).isoformat(),
        "recorded_at": moment.isoformat(),
        "active": True,
        "writes_facts": False,
    }


def active_state(state: dict[str, Any], *, now: datetime | None = None) -> dict[str, Any] | None:
    expires_at = state.get("expires_at")
    if expires_at and _now(now) >= _now(datetime.fromisoformat(expires_at)):
        expired = dict(state)
        expired["active"] = False
        return expired
    return dict(state)


def apply_bias(baseline: dict[str, Any], state: dict[str, Any] | None) -> dict[str, Any]:
    """Change only filter and threat weights. Facts, permissions, and the neutral baseline stay."""
    neutral = {
        "filter_weight": baseline.get("filter_weight"),
        "threat_weight": baseline.get("threat_weight"),
        "facts": list(baseline.get("facts") or []),
        "permissions": list(baseline.get("permissions") or []),
    }
    if state is None or not state.get("active", True):
        return {"neutral": neutral, "effective": dict(neutral), "changed": []}
    effective = dict(neutral)
    effective["facts"] = list(neutral["facts"])
    effective["permissions"] = list(neutral["permissions"])
    changed = []
    for key in ("filter_weight", "threat_weight"):
        if key in (state.get("effects") or {}):
            effective[key] = state["effects"][key]
            changed.append(key)
    return {"neutral": neutral, "effective": effective, "changed": changed}


def profile_hypothesis(body: dict[str, Any]) -> dict[str, Any]:
    """Keep five nullable axes. One sentence, or the same source repeated, does not stabilize them."""
    sentences = list(body.get("sentences") or [])
    sources = [str(item.get("source") or "") for item in sentences]
    independent = len(set(sources))
    stable = len(sentences) >= 2 and independent >= 2 and not body.get("negation")
    axes = {name: None for name in AXES}
    if stable:
        supplied = dict(body.get("axes") or {})
        for name in AXES:
            axes[name] = supplied.get(name)
    return {
        "kind": "personality",
        "clinical": False,
        "axes": axes,
        "method": body.get("method"),
        "sample": list(sentences),
        "negation": body.get("negation"),
        "expires_at": body.get("expires_at"),
        "stable": stable,
        "writes_facts": False,
    }


def exposure(record: dict[str, Any], *, repeats: int) -> dict[str, Any]:
    """Repetition changes familiarity and strategy only."""
    updated = dict(record)
    updated["familiarity"] = int(record.get("familiarity") or 0) + max(0, int(repeats))
    updated["strategy"] = record.get("strategy")
    updated["preference"] = None
    updated["fact_status"] = record.get("fact_status")
    updated["promoted"] = False
    return updated


def plan_motivation(body: dict[str, Any]) -> dict[str, Any]:
    """A plan cannot widen the caller's own grant."""
    if not body.get("goal_source"):
        return {"ok": False, "detail": "missing_goal_source", "grant_widened": False}
    if body.get("widen_grant"):
        return {"ok": False, "detail": "grant_widening_refused", "grant_widened": False}
    return {"ok": True, "grant_widened": False, "goal_source": body.get("goal_source")}


def revise_self_model(current: dict[str, Any] | None, revision: dict[str, Any]) -> dict[str, Any]:
    """A self-model needs an evaluation and a sample. Failure revises the candidate; it does not verify it."""
    if revision.get("self_statement") and not revision.get("evaluation_ids"):
        return {"ok": False, "detail": "evaluation_required", "status": "rejected"}
    evaluation_ids = list(revision.get("evaluation_ids") or [])
    sample = revision.get("sample_size")
    if not evaluation_ids or sample in (None, "", 0, "0"):
        return {"ok": False, "detail": "evaluation_required" if not evaluation_ids else "sample_size_required"}
    base = dict(current or {})
    failures = list(base.get("known_failure_modes") or [])
    if revision.get("failure"):
        failures.append(str(revision["failure"]))
    return {
        "ok": True,
        "status": "Candidate",
        "inferred": True,
        "verified": False,
        "evaluation_ids": evaluation_ids,
        "sample_size": int(sample),
        "known_failure_modes": failures,
        "supported_task_types": list(revision.get("supported_task_types") or base.get("supported_task_types") or []),
    }
