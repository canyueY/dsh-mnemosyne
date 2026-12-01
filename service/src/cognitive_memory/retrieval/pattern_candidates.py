"""Conservative pattern separation. Output is a candidate, never a fact."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Pattern:
    ref: str
    bank: str
    entity: str | None = None
    event: str | None = None
    predicate: str | None = None
    value: str | None = None
    polarity: bool | None = None
    valid_at: datetime | None = None
    scope: str | None = None


@dataclass(frozen=True)
class PatternCandidate:
    relation: str
    left_ref: str
    right_ref: str
    epistemic: str = "hypothesis"


def classify_pattern(left: Pattern, right: Pattern, *, authorized, recheck,
                     similar: bool, related_event: bool = False,
                     explicit_supersedes: bool = False) -> PatternCandidate | None:
    if not all(authorized(item) for item in (left, right)):
        return None
    relation = "similar" if similar else "unknown"
    same_entity = bool(left.entity and left.entity == right.entity)
    same_context = bool(left.scope and left.scope == right.scope)
    times = (left.valid_at, right.valid_at)
    if any(t is not None and t.utcoffset() is None for t in times):
        raise ValueError("absolute timestamps required")
    left_time, right_time = (t.timestamp() if t is not None else None for t in times)
    if same_context and same_entity:
        relation = "same_entity"
        same_predicate = bool(left.predicate and left.predicate == right.predicate)
        same_property = (same_predicate and left.value is not None and left.value == right.value
                         and left.polarity is not None and right.polarity is not None)
        if left.event and left.event == right.event:
            relation = "same_event"
        elif related_event and left.event and right.event:
            relation = "related_event"
        if same_property and left_time is not None and left_time == right_time:
            relation = "equivalent" if left.polarity == right.polarity else "contradicts"
        elif (same_predicate and explicit_supersedes and left_time is not None
              and right_time is not None and left_time > right_time):
            relation = "supersedes"
    return PatternCandidate(relation, left.ref, right.ref) if recheck() else None
