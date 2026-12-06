"""Content-free runtime windows and isolated resource control for CCA-7."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import product
from math import floor, isfinite
from typing import Literal
import re

from cognitive_memory.cognition.profile_scope import absolute_time


@dataclass(frozen=True)
class Resources:
    cpu: int
    memory: int
    disk: int

    def __post_init__(self):
        if any(type(v) is not int or v < 0 for v in (self.cpu, self.memory, self.disk)):
            raise ValueError("resource units must be nonnegative integers")

    def __add__(self, other):
        return Resources(self.cpu+other.cpu, self.memory+other.memory, self.disk+other.disk)

    def fits(self, limit):
        return self.cpu <= limit.cpu and self.memory <= limit.memory and self.disk <= limit.disk

    def remaining_after(self, spent):
        return Resources(max(0, self.cpu-spent.cpu), max(0, self.memory-spent.memory), max(0, self.disk-spent.disk))

    def cap(self, other):
        return Resources(min(self.cpu, other.cpu), min(self.memory, other.memory), min(self.disk, other.disk))


@dataclass(frozen=True)
class Fraction:
    numerator: int
    evaluated: int

    def __post_init__(self):
        if type(self.numerator) is not int or type(self.evaluated) is not int or not 0 <= self.numerator <= self.evaluated:
            raise ValueError("invalid telemetry denominator")

    @property
    def rate(self) -> float | None:
        return self.numerator / self.evaluated if self.evaluated else None


@dataclass(frozen=True)
class RuntimeWindow:
    correlation_id: str
    policy_version: str
    start: datetime
    end: datetime
    foreground: Resources | None
    foreground_p95_ms: float | None
    context_used: int | None
    context_limit: int | None
    queue_depth: int | None
    queue_cpu: int | None
    oldest_wait_ticks: int | None
    failures: Fraction | None
    conflicts: int | None
    retrieval_coverage: Fraction | None
    maintenance_spend: Resources | None
    request_slots: Fraction | None = None

    def __post_init__(self):
        if not all(re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", v) for v in (self.correlation_id, self.policy_version)):
            raise ValueError("telemetry requires opaque correlation and version identifiers")
        if absolute_time(self.start) >= absolute_time(self.end):
            raise ValueError("empty telemetry window")
        if any(v is not None and (type(v) is not int or v < 0) for v in (
                self.context_used, self.context_limit, self.queue_depth, self.queue_cpu,
                self.oldest_wait_ticks, self.conflicts)):
            raise ValueError("invalid telemetry counter")
        if self.foreground_p95_ms is not None and (not isfinite(self.foreground_p95_ms) or self.foreground_p95_ms < 0):
            raise ValueError("invalid latency")
        if self.queue_depth == 0 and (self.queue_cpu or self.oldest_wait_ticks):
            raise ValueError("empty queue cannot have cost or age")


@dataclass(frozen=True)
class ControlPolicy:
    version: str
    capacity: Resources
    foreground_reserve: Resources
    maintenance_limit: Resources
    max_foreground_p95_ms: float
    latency_ms_per_cpu: float
    fixed_cpu: int
    alpha: float
    max_sample_age: timedelta
    horizon: int
    levels: tuple[int, ...]
    backlog_weight: float
    wait_weight: float
    latency_weight: float
    work_weight: float
    switching_weight: float

    def __post_init__(self):
        weights = (self.backlog_weight, self.wait_weight, self.latency_weight,
                   self.work_weight, self.switching_weight)
        if (not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", self.version)
                or not self.foreground_reserve.fits(self.capacity) or not self.maintenance_limit.fits(self.capacity)
                or not isfinite(self.max_foreground_p95_ms) or self.max_foreground_p95_ms <= 0
                or not isfinite(self.latency_ms_per_cpu) or self.latency_ms_per_cpu <= 0
                or not 0 < self.alpha <= 1 or self.max_sample_age <= timedelta()
                or type(self.fixed_cpu) is not int or self.fixed_cpu < 0 or type(self.horizon) is not int
                or not 1 <= self.horizon <= 4 or not 1 <= len(self.levels) <= 8
                or tuple(sorted(set(self.levels))) != self.levels or self.levels[0] != 0
                or any(type(x) is not int or x < 0 or x > self.maintenance_limit.cpu for x in self.levels)
                or any(not isfinite(w) or w < 0 for w in weights)):
            raise ValueError("invalid controller policy")


@dataclass(frozen=True)
class Quota:
    mode: str
    resources: Resources
    status: Literal["ready", "missing_or_stale", "foreground_protected"]
    correlation_id: str
    policy_version: str
    valid_until: datetime
    evaluated_sequences: int = 0


def _cpu_ceiling(policy: ControlPolicy, load: float, p95: float) -> int:
    headroom = policy.capacity.cpu - policy.foreground_reserve.cpu - load
    latency_room = (policy.max_foreground_p95_ms - p95) / policy.latency_ms_per_cpu
    return max(0, min(policy.maintenance_limit.cpu, floor(headroom), floor(latency_room)))


def maintenance_quota(windows: tuple[RuntimeWindow, ...], policy: ControlPolicy, *, now: datetime,
                      mode: Literal["fixed", "ewma", "mpc"]) -> Quota:
    """Use bounded history of one policy version, with current capacity as a hard cap."""
    if not 1 <= len(windows) <= 32 or mode not in ("fixed", "ewma", "mpc"):
        raise ValueError("explicit bounded telemetry and mode required")
    current = windows[-1]
    now = absolute_time(now)
    end = absolute_time(current.end)
    valid_until = end + policy.max_sample_age
    empty = Resources(0, 0, 0)
    def result(status, resources=empty, evaluated=0):
        return Quota(mode, resources, status, current.correlation_id, policy.version, valid_until, evaluated)

    token_window_known = current.context_used is not None and current.context_limit is not None
    request_slots_known = current.request_slots is not None and current.request_slots.evaluated > 0
    if (current.policy_version != policy.version or not end <= now < valid_until
            or current.foreground is None or current.foreground_p95_ms is None
            or current.queue_cpu is None or current.queue_depth is None
            or not (token_window_known or request_slots_known)):
        return result("missing_or_stale")
    for previous, following in zip(windows, windows[1:]):
        if absolute_time(previous.end) > absolute_time(following.start):
            raise ValueError("overlapping telemetry windows")
    reserved = current.foreground + policy.foreground_reserve
    if not reserved.fits(policy.capacity):
        return result("foreground_protected")
    available = policy.capacity.remaining_after(reserved).cap(policy.maintenance_limit)
    hard_cap = min(available.cpu, _cpu_ceiling(policy, current.foreground.cpu, current.foreground_p95_ms))
    if ((token_window_known and current.context_used >= current.context_limit)
            or (request_slots_known and current.request_slots.numerator >= current.request_slots.evaluated)
            or not hard_cap):
        return result("foreground_protected")
    if current.queue_cpu == 0:
        return result("ready")
    if mode == "fixed":
        choice = min(hard_cap, policy.fixed_cpu, current.queue_cpu)
        return result("ready", Resources(choice, available.memory, available.disk))

    history = [current]
    for row in reversed(windows[:-1]):
        if (row.policy_version != policy.version or row.foreground is None or row.foreground_p95_ms is None
                or absolute_time(row.end) != absolute_time(history[-1].start)):
            break
        history.append(row)
    smooth_cpu = float(history[-1].foreground.cpu)
    smooth_p95 = history[-1].foreground_p95_ms
    for row in reversed(history[:-1]):
        smooth_cpu += policy.alpha * (row.foreground.cpu - smooth_cpu)
        smooth_p95 += policy.alpha * (row.foreground_p95_ms - smooth_p95)
    if mode == "ewma":
        cap = _cpu_ceiling(policy, smooth_cpu, smooth_p95)
        return result("ready", Resources(min(hard_cap, cap, current.queue_cpu), available.memory, available.disk))

    # Bounded damped level-and-trend prediction. It uses past windows only.
    cpu_trend = (current.foreground.cpu - history[1].foreground.cpu) if len(history) > 1 else 0
    p95_trend = (current.foreground_p95_ms - history[1].foreground_p95_ms) if len(history) > 1 else 0
    queue_trend = max(0, current.queue_cpu - (history[1].queue_cpu or 0)) if len(history) > 1 else 0
    caps = [hard_cap]
    latencies = [current.foreground_p95_ms]
    for offset in range(1, policy.horizon):
        damp = (1 - 0.5**offset)
        cpu = max(0, smooth_cpu + cpu_trend*damp)
        latency = max(0, smooth_p95 + p95_trend*damp)
        caps.append(_cpu_ceiling(policy, cpu, latency))
        latencies.append(latency)
    per_step = [tuple(level for level in policy.levels if level <= cap) for cap in caps]
    best_choice = 0
    best_score = float("inf")
    evaluated = 0
    for sequence in product(*per_step):
        queued = current.queue_cpu
        previous_cpu = current.maintenance_spend.cpu if current.maintenance_spend else 0
        score = 0.0
        age = current.oldest_wait_ticks or 0
        for i, level in enumerate(sequence):
            if i:
                queued += queue_trend
            spent = min(queued, level)
            queued -= spent
            score += (policy.backlog_weight*queued + policy.wait_weight*min(8, age+i)*queued
                      + policy.latency_weight*(latencies[i]+spent*policy.latency_ms_per_cpu)
                      + policy.work_weight*spent + policy.switching_weight*abs(spent-previous_cpu))
            previous_cpu = spent
        evaluated += 1
        if score < best_score:
            best_score = score
            best_choice = min(sequence[0], current.queue_cpu)
    return result("ready", Resources(best_choice, available.memory, available.disk), evaluated)
