"""Credit assignment and isolated learning candidates. Rewards do not verify claims."""

from __future__ import annotations

import random
from typing import Any


def attribute(outcome: dict[str, Any]) -> dict[str, Any]:
    """Keep execution, fact, and expression causes as separate candidates."""
    candidates = []
    for kind in ("execution", "fact", "expression"):
        note = (outcome.get(kind) or "").strip()
        if note:
            candidates.append({"kind": kind, "note": note, "verified": False})
    return {"candidates": candidates, "mixed": False, "claim_confidence": None}


def associate_replay(events: list[dict[str, Any]], *, seed: int) -> list[str | None]:
    rng = random.Random(seed)
    order = list(events)
    rng.shuffle(order)
    return [item.get("id") for item in order]


def reinforcement_schedule(kind: str, *, steps: int, seed: int) -> dict[str, Any]:
    """A seeded schedule for an isolated agent experiment. It is not applied to a user."""
    if kind not in {"continuous", "fixed", "variable"}:
        raise ValueError("schedule kind must be continuous, fixed, or variable")
    rng = random.Random(seed)
    if kind == "continuous":
        rewards = [1] * steps
    elif kind == "fixed":
        rewards = [1 if index % 3 == 2 else 0 for index in range(steps)]
    else:
        rewards = [1 if rng.random() < 0.4 else 0 for _ in range(steps)]
    return {"kind": kind, "seed": seed, "rewards": rewards, "applied_to_user": False, "isolated_agent": True}


def strategy_update(signal: dict[str, Any]) -> dict[str, Any]:
    """A reward or self-evaluation can propose a strategy. It cannot raise claim confidence or skip the gate."""
    return {
        "strategy": signal.get("strategy"),
        "source": signal.get("source"),
        "claim_confidence_delta": 0,
        "gate_bypassed": False,
        "verified": False,
    }


def transfer(structure: dict[str, Any], held_out: dict[str, Any]) -> dict[str, Any]:
    """A new structure may help a held-out task. Original sources and counterevidence stay."""
    return {
        "held_out_gain": held_out.get("gain"),
        "source_refs": list(structure.get("source_refs") or []),
        "counterevidence": list(structure.get("counterevidence") or []),
        "sources_replaced": False,
    }


def schema_change(anomaly: dict[str, Any]) -> dict[str, Any]:
    """Anomaly to proposal, independent evaluation, shadow, change plan, and rollback."""
    proposal = {"id": anomaly.get("id"), "status": "proposed", "verified": False}
    evaluation = {"independent": True, "accept": bool(anomaly.get("accept"))}
    shadow = {"enabled": True, "writes_facts": False}
    plan = {"status": "shadow" if evaluation["accept"] else "rejected"}
    rolled = {"status": "rolled_back", "restored": anomaly.get("previous")}
    return {
        "proposal": proposal,
        "evaluation": evaluation,
        "shadow": shadow,
        "plan": plan,
        "rollback": rolled,
    }
