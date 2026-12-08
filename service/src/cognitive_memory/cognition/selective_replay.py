"""Isolated tagged replay scheduler. The executor only returns candidate drafts."""
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import Enum
from math import isfinite
from time import monotonic
from typing import Callable, Iterable, Mapping


class ReplayTag(str, Enum):
    NOVELTY = "novelty"
    CONFLICT = "conflict"
    CORRECTION = "correction"
    GOAL_RELEVANCE = "goal_relevance"
    OUTCOME = "outcome"
    INCOMPLETE = "incomplete"
    GENERALIZATION = "generalization"
    DEPENDENCY = "dependency"


@dataclass(frozen=True)
class ReplayJob:
    ref: str
    revision: int
    group: str
    tags: frozenset[ReplayTag]
    cost: int = 1
    waiting: float = 0
    prior_runs: int = 0

    def key(self, version: str) -> tuple[str, int, str]:
        return self.ref, self.revision, version


@dataclass(frozen=True)
class ReplayPolicy:
    version: str
    weights: Mapping[ReplayTag, float]
    waiting_weight: float
    repeat_penalty: float
    fair: bool
    budget: int
    max_jobs: int
    max_scan: int
    max_attempts: int
    failure_limit: int
    timeout: float


@dataclass(frozen=True)
class ReplayDraft:
    source: str
    reason: str
    kind: str = "hypothesis"


@dataclass(frozen=True)
class ReplayResult:
    drafts: tuple[ReplayDraft, ...]
    completed: frozenset[tuple[str, int, str]]
    spent: int
    attempts: int
    stop_reason: str
    # Completion resets scheduling priority for this input revision only.


def bucket_by_tag_priority(jobs: Iterable[ReplayJob], policy: ReplayPolicy) -> list[ReplayJob]:
    """Partition jobs into descending ReplayTag-weight buckets to prevent tail conflict starvation."""
    buckets: dict[float, list[ReplayJob]] = defaultdict(list)
    for job in jobs:
        top_w = max((policy.weights.get(tag, 0.0) for tag in job.tags), default=0.0)
        buckets[top_w].append(job)
    ordered: list[ReplayJob] = []
    for w in sorted(buckets.keys(), reverse=True):
        ordered.extend(buckets[w])
    return ordered


def replay(jobs: Iterable[ReplayJob], policy: ReplayPolicy, *,
           visible: Callable[[ReplayJob], bool], lease_current: Callable[[], bool],
           executor: Callable[[ReplayJob], ReplayDraft],
           completed: frozenset[tuple[str, int, str]] = frozenset(),
           cancelled: Callable[[], bool] = lambda: False,
           clock: Callable[[], float] = monotonic,
           tag_bucketed: bool = False) -> ReplayResult:
    """Single-threaded, cooperative timeout. A callback must be pure and bounded.

    The lease callback may use the existing worker fence. This function never
    persists a draft, advances a production watermark, or acquires a lease.
    """
    numeric = (*policy.weights.values(), policy.waiting_weight, policy.repeat_penalty, policy.timeout)
    if (not policy.version or not all(isfinite(x) and x >= 0 for x in numeric)
            or policy.timeout <= 0 or min(policy.budget, policy.max_jobs, policy.max_scan,
                                         policy.max_attempts, policy.failure_limit) < 1):
        raise ValueError("invalid replay policy")
    deadline = clock() + policy.timeout
    spent = attempts = failures = 0
    drafts = []
    done = set(completed)
    accepted = []

    def stop():
        if cancelled():
            return "cancelled"
        if not lease_current():
            return "stale_lease"
        if clock() >= deadline:
            return "timeout"
        return None

    def result(reason):
        if not lease_current() or not all(visible(job) for job in accepted) or not lease_current():
            return ReplayResult((), completed, spent, attempts, "stale_lease")
        return ReplayResult(tuple(drafts), frozenset(done), spent, attempts, reason)

    ranked = []
    definitions = {}
    scan_source = bucket_by_tag_priority(jobs, policy)[:policy.max_scan] if tag_bucketed else jobs
    for index, job in enumerate(scan_source, 1):
        reason = stop()
        if reason:
            return result(reason)
        if index > policy.max_scan:
            return result("scan_budget")
        if not visible(job):
            continue
        if (not job.ref or not job.group or job.revision < 0 or job.cost < 1 or job.prior_runs < 0
                or not isfinite(job.waiting) or job.waiting < 0):
            raise ValueError("invalid replay job")
        key = job.key(policy.version)
        if key in definitions and definitions[key] != job:
            raise ValueError("conflicting replay job identity")
        if key in done or key in definitions:
            continue
        definitions[key] = job
        priority = (sum(policy.weights.get(tag, 0.0) for tag in sorted(job.tags))
                    + policy.waiting_weight * job.waiting - policy.repeat_penalty * job.prior_runs)
        if not isfinite(priority):
            raise ValueError("replay priority outside numerical range")
        ranked.append((-priority, job.ref, job.revision, job))
    ranked.sort()
    if policy.fair:
        grouped = defaultdict(deque)
        for _, _, _, job in ranked:
            grouped[job.group].append(job)
        groups = deque(grouped.values())
        ordered = []
        while groups:
            group = groups.popleft()
            ordered.append(group.popleft())
            if group:
                groups.append(group)
    else:
        ordered = [item[3] for item in ranked]

    for job in ordered:
        if len(drafts) >= policy.max_jobs:
            return result("job_budget")
        if job.cost > policy.budget - spent:
            continue
        for _ in range(policy.max_attempts):
            reason = stop()
            if reason:
                return result(reason)
            if not visible(job):
                break
            if job.cost > policy.budget - spent:
                break
            attempts += 1
            spent += job.cost
            try:
                draft = executor(job)
                if draft.source != job.ref or draft.kind != "hypothesis":
                    raise ValueError("executor returned an invalid draft")
            except Exception:
                failures += 1
                if failures >= policy.failure_limit:
                    return result("circuit_open")
                continue
            reason = stop()
            if reason:
                return result(reason)
            if not visible(job):
                break
            drafts.append(draft)
            accepted.append(job)
            done.add(job.key(policy.version))
            failures = 0
            break
    return result("budget" if spent >= policy.budget else "exhausted")
