"""Costed, bounded decision proposals for isolated metacognition experiments."""
from dataclasses import dataclass
from math import isfinite
from typing import Callable, Iterable

from cognitive_memory.metacognition.diagnostics import Action, Issue, ROUTES, Signals, diagnose


@dataclass(frozen=True)
class Option:
    action: Action
    cost: float
    expected_loss_drop: float | None


@dataclass(frozen=True)
class Decision:
    action: Action
    issues: tuple[Issue, ...]
    reason: str
    cost: float = 0
    net_gain: float | None = None


def choose_action(signals: Signals, options: Iterable[Option], *, budget: float,
                  cost_per_unit: float, estimated_answer_risk: float | None,
                  max_answer_risk: float, authorized: Callable[[Action], bool],
                  recheck: Callable[[], bool], use_diagnosis: bool = True) -> Decision:
    if (not all(isfinite(x) and x >= 0 for x in (budget, cost_per_unit, max_answer_risk))
            or max_answer_risk > 1 or (estimated_answer_risk is not None
                                      and not 0 <= estimated_answer_risk <= 1)):
        raise ValueError("invalid control policy or risk")
    issues = diagnose(signals)
    if Issue.PERMISSION in issues or not recheck():
        return Decision(Action.REFUSE, (Issue.PERMISSION,), "authorization_required")
    if Issue.RESOURCE in issues:
        return Decision(Action.PAUSE, issues, "resources_unavailable")
    routing = ROUTES.get(issues[0]) if issues and use_diagnosis else None
    chosen = None
    seen = set()
    for item in options:
        if item.action in seen:
            raise ValueError("duplicate action")
        seen.add(item.action)
        if not isfinite(item.cost) or item.cost <= 0:
            raise ValueError("option requires positive finite cost")
        if item.action in {Action.ANSWER, Action.PAUSE, Action.REFUSE}:
            raise ValueError("terminal actions cannot be costed options")
        if item.expected_loss_drop is None:
            continue
        if not isfinite(item.expected_loss_drop) or item.expected_loss_drop < 0:
            raise ValueError("invalid expected gain")
        if item.cost > budget or routing is not None and item.action not in routing or not authorized(item.action):
            continue
        gain = item.expected_loss_drop - cost_per_unit * item.cost
        if gain <= 0:
            continue
        if chosen is None or (-gain, item.cost, item.action.value) < chosen[0]:
            chosen = (-gain, item.cost, item.action.value), item, gain
    if not recheck():
        return Decision(Action.REFUSE, (Issue.PERMISSION,), "authorization_changed")
    if chosen:
        _, item, gain = chosen
        return Decision(item.action, issues, "positive_expected_gain", item.cost, gain)
    if (not issues and estimated_answer_risk is not None and estimated_answer_risk <= max_answer_risk
            and authorized(Action.ANSWER)):
        if not recheck():
            return Decision(Action.REFUSE, (Issue.PERMISSION,), "authorization_changed")
        return Decision(Action.ANSWER, issues, "within_risk_bound")
    return Decision(Action.PAUSE, issues, "insufficient_support_or_gain")
