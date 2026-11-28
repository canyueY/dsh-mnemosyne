"""Candidate conditional hyperedges over authorized use observations."""
from collections import defaultdict
from dataclasses import dataclass
from typing import Callable, Iterable

from cognitive_memory.cognition.profile_scope import ProfileScope


@dataclass(frozen=True)
class UseOccurrence:
    scope: ProfileScope
    ref: str
    origin: str
    object_id: str
    action: str
    outcome: str
    observed: bool
    supports: bool


@dataclass(frozen=True)
class Affordance:
    scope: ProfileScope
    object_id: str
    action: str
    outcome: str
    support_roots: frozenset[str]
    counter_roots: frozenset[str]
    source_refs: tuple[str, ...]
    kind: str = "hypothesis"


def induce_affordances(observations: Iterable[UseOccurrence], *, scope: ProfileScope,
                       min_roots: int, scan_limit: int, visible: Callable[[UseOccurrence], bool],
                       recheck: Callable[[], bool],
                       withdrawn_origins: frozenset[str] = frozenset()) -> tuple[Affordance, ...] | None:
    if min(min_roots, scan_limit) < 1:
        raise ValueError("positive inference and scan bounds required")
    if not recheck():
        return None
    selected = {}
    for i, record in enumerate(observations, 1):
        if i > scan_limit:
            return None
        if record.scope != scope or not record.observed or record.origin in withdrawn_origins or not visible(record):
            continue
        if not all(x.strip() for x in (record.ref, record.origin, record.object_id, record.action, record.outcome)):
            raise ValueError("incomplete observation")
        if record.ref in selected and selected[record.ref] != record:
            return None
        selected[record.ref] = record
    groups = defaultdict(list)
    for record in selected.values():
        groups[(record.object_id, record.action, record.outcome)].append(record)
    result = []
    for identity, rows in sorted(groups.items()):
        positive = frozenset(row.origin for row in rows if row.supports)
        negative = frozenset(row.origin for row in rows if not row.supports)
        independent = positive - negative
        if len(independent) >= min_roots:
            result.append(Affordance(scope, *identity, independent, negative, tuple(sorted(x.ref for x in rows))))
    return tuple(result) if all(visible(row) for row in selected.values()) and recheck() else None
