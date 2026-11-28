"""Source-linked, condition-specific attempt trajectories without personality scores."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Iterable, Literal

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time as _utc
from cognitive_memory.metacognition.calibration import BetaPosterior, Cohort, LabeledPrediction, beta_base_rate


@dataclass(frozen=True)
class TaskConditions:
    scope: ProfileScope
    task_family: str
    strategy: str
    tool_version: str
    assistance: str
    evaluation_version: str


@dataclass(frozen=True)
class Attempt:
    ref: str
    origin: str
    conditions: TaskConditions
    outcome: Literal["success", "failure", "blocked", "unknown"]
    observed_at: datetime
    recorded_at: datetime
    source: Literal["execution", "user", "self_eval"]
    evidence_refs: tuple[str, ...] = ()
    blockers: tuple[str, ...] = ()


@dataclass(frozen=True)
class Trajectory:
    conditions: TaskConditions
    attempts: tuple[Attempt, ...]
    excluded_refs: tuple[str, ...]
    conflicting_origins: frozenset[str]
    posterior: BetaPosterior | None


def conditional_trajectory(records: Iterable[Attempt], *, conditions: TaskConditions, as_of: datetime,
                           enabled: bool, visible: Callable[[Attempt], bool], recheck: Callable[[], bool],
                           min_roots: int, scan_limit: int, prior_alpha: float, prior_beta: float,
                           since: datetime | None = None, withdrawn: frozenset[str] = frozenset(),
                           withdrawn_origins: frozenset[str] = frozenset()) -> Trajectory | None:
    at = _utc(as_of)
    lower = _utc(since) if since is not None else None
    if (min(min_roots, scan_limit) < 1 or lower is not None and lower > at
            or not all(x.strip() for x in (conditions.task_family, conditions.strategy, conditions.tool_version,
                                           conditions.assistance, conditions.evaluation_version))):
        raise ValueError("explicit attempt conditions and positive budget required")
    if not enabled or not recheck():
        return None
    seen = {}
    for i, row in enumerate(records, 1):
        if i > scan_limit:
            return None
        if row.conditions != conditions or row.ref in withdrawn or row.origin in withdrawn_origins or not visible(row):
            continue
        timestamp = _utc(row.observed_at)
        recorded = _utc(row.recorded_at)
        if recorded < timestamp:
            raise ValueError("attempt recorded before event")
        if recorded > at or lower is not None and timestamp < lower:
            continue
        if not row.ref.strip() or not row.origin.strip():
            raise ValueError("missing attempt identity")
        if row.ref in seen and seen[row.ref] != row:
            raise ValueError("conflicting attempt identity")
        seen[row.ref] = row

    attempts = tuple(sorted(seen.values(), key=lambda r: (_utc(r.observed_at), r.ref)))
    groups = defaultdict(list)
    excluded = set()
    for row in attempts:
        if (row.source not in {"user", "execution"} or row.outcome not in {"success", "failure"}
                or row.blockers or not any(ref.strip() for ref in row.evidence_refs)):
            excluded.add(row.ref)
        else:
            groups[row.origin].append(row)
    conflicting = frozenset(origin for origin, rows in groups.items() if len({r.outcome for r in rows}) > 1)
    for origin in conflicting:
        excluded.update(row.ref for row in groups[origin])
    valid = [LabeledPrediction(origin, 0, rows[0].outcome=="success")
             for origin, rows in groups.items() if origin not in conflicting]
    cohort = Cohort(conditions.task_family, conditions.evaluation_version, "exact_attempt_conditions",
                    "task_outcome")
    posterior = beta_base_rate(valid, cohort=cohort, requested=cohort, min_groups=min_roots,
                               alpha=prior_alpha, beta=prior_beta)
    result = Trajectory(conditions, attempts, tuple(sorted(excluded)), conflicting, posterior)
    return result if all(visible(row) for row in attempts) and recheck() else None
