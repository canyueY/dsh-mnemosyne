"""Recompute advisory need priorities from explicit, current inputs."""
from dataclasses import dataclass
from math import isfinite

from cognitive_memory.cognition.domain_router import Domain

_NEEDS = {
    "WCD": {"work_blocker": False, "long_term_goal": False, "exploration": False, "work_capacity": True},
    "PCD": {"rest": True, "do_not_disturb": True, "belonging": False,
            "exploration": False, "long_term_goal": False},
}
CRITICAL_AT = 0.70


@dataclass(frozen=True)
class NeedSignal:
    need: str
    state_gap: float
    context_urgency: float
    long_term_goal_weight: float
    satisfaction_trend: float

    def __post_init__(self):
        if not all(isfinite(value) and 0 <= value <= 1 for value in (
            self.state_gap, self.context_urgency, self.long_term_goal_weight,
        )) or not isfinite(self.satisfaction_trend) or not -1 <= self.satisfaction_trend <= 1:
            raise ValueError("invalid_need_signal")

    @property
    def urgency(self):
        # Positive trend is recent relief. A resolved gap always has zero urgency.
        pressure = (0.55 + 0.25 * self.context_urgency + 0.20 * self.long_term_goal_weight
                    - 0.20 * self.satisfaction_trend)
        return round(self.state_gap * min(1.0, pressure), 6)


@dataclass(frozen=True)
class NeedPriority:
    need: str
    urgency: float
    critical: bool
    foundational: bool


def rank_needs(domain: Domain, signals: tuple[NeedSignal, ...]) -> tuple[NeedPriority, ...]:
    allowed = _NEEDS.get(domain, {})
    if len({signal.need for signal in signals}) != len(signals):
        raise ValueError("duplicate_need")
    if any(signal.need not in allowed for signal in signals):
        raise ValueError("need_outside_domain")
    priorities = [NeedPriority(signal.need, signal.urgency, signal.urgency >= CRITICAL_AT, allowed[signal.need])
                  for signal in signals if signal.urgency > 0]
    # Below the critical point, return attention to outstanding foundational needs.
    return tuple(sorted(priorities, key=lambda item: (
        not item.critical, not item.foundational if not item.critical else False, -item.urgency, item.need,
    )))
