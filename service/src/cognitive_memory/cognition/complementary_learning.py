"""Two-rate candidate induction over source-linked observations, with no persistence."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable


@dataclass(frozen=True)
class Experience:
    observation_ref: str
    origin: str
    scope: str
    pattern: str
    supports: bool
    occurred_at: datetime
    synthetic: bool = False


@dataclass(frozen=True)
class RuleCandidate:
    scope: str
    pattern: str
    supporting_origins: frozenset[str]
    counter_origins: frozenset[str]
    observations: tuple[str, ...]
    kind: str = "hypothesis"


def encode(experience: Experience) -> Experience:
    if not all((experience.observation_ref, experience.origin, experience.scope, experience.pattern)):
        raise ValueError("observation, root, scope and pattern are required")
    if experience.occurred_at.utcoffset() is None:
        raise ValueError("absolute observation time required")
    return experience


def induct(experiences: Iterable[Experience], *, as_of: datetime, min_independent_support: int,
           max_observations: int) -> tuple[RuleCandidate, ...]:
    """Slow loop: keep opposing origins and refuse ambiguous same-root support."""
    if as_of.utcoffset() is None or min(min_independent_support, max_observations) < 1:
        raise ValueError("invalid induction boundary")
    support, counter, sources = defaultdict(set), defaultdict(set), defaultdict(set)
    seen = {}
    at = as_of.astimezone(timezone.utc)
    for i, row in enumerate(experiences, 1):
        if i > max_observations:
            raise ValueError("induction scan budget exceeded")
        row = encode(row)
        if row.synthetic or row.occurred_at.astimezone(timezone.utc) > at:
            continue
        if row.observation_ref in seen and seen[row.observation_ref] != row:
            raise ValueError("conflicting observation identity")
        seen[row.observation_ref] = row
        key = (row.scope, row.pattern)
        (support if row.supports else counter)[key].add(row.origin)
        sources[key].add(row.observation_ref)
    result = []
    for key in sorted(sources):
        positive = support[key] - counter[key]
        if len(positive) >= min_independent_support:
            result.append(RuleCandidate(*key, frozenset(positive), frozenset(counter[key]), tuple(sorted(sources[key]))))
    return tuple(result)
