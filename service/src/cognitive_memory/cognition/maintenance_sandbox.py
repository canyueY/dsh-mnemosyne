"""Bounded CCA-7 maintenance runner for pre-authorized, isolated read-only probes."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from math import isfinite
from threading import Event, Lock
from time import monotonic
from typing import Callable, Iterable, Literal

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time
from cognitive_memory.cognition.runtime_control import ControlPolicy, Resources, RuntimeWindow, maintenance_quota


class MaintenanceKind(str, Enum):
    REPLAY = "selective_replay"
    LINEAGE = "lineage_review"
    CONFLICT = "conflict_review"
    EXPIRY = "knowledge_expiry"
    SCHEMA = "schema_applicability"
    INDEX = "retrieval_index_health"
    STRATEGY = "strategy_expiry"
    EXPERIMENT = "experiment_proposal"


@dataclass(frozen=True)
class MaintenanceJob:
    scope: ProfileScope
    ref: str
    revision: int
    kind: MaintenanceKind
    group: str
    queued_at: datetime
    cost: Resources

    def __post_init__(self):
        if (not self.ref.strip() or not self.group.strip() or type(self.revision) is not int
                or self.revision < 1 or not isinstance(self.kind, MaintenanceKind) or self.cost.cpu < 1):
            raise ValueError("invalid maintenance job")
        absolute_time(self.queued_at)

    def key(self, version: str):
        return self.ref, self.revision, version


class Finding(str, Enum):
    CLEAR = "clear"
    REVIEW = "needs_review"
    PROPOSAL = "candidate"


@dataclass(frozen=True)
class RoundLimits:
    max_scan: int
    max_attempts: int
    failure_limit: int
    cooldown_rounds: int
    timeout_s: float

    def __post_init__(self):
        for n in (self.max_scan, self.max_attempts, self.failure_limit, self.cooldown_rounds):
            if type(n) is not int or n < 1:
                raise ValueError("positive round limits required")
        if not isfinite(self.timeout_s) or self.timeout_s <= 0:
            raise ValueError("finite maintenance deadline required")


@dataclass(frozen=True)
class MaintenanceReceipt:
    correlation_id: str
    policy_version: str
    lease_generation: int
    stop_reason: str
    budget: Resources
    spent: Resources
    attempts: int
    completed: int
    failures: int
    findings: tuple[tuple[MaintenanceKind, Finding, int], ...]


class MaintenanceSandbox:
    """One scope and one in-flight round. Lease identity comes from the caller's fence."""

    def __init__(self, scope: ProfileScope, *, max_tracked: int):
        if type(max_tracked) is not int or max_tracked < 1:
            raise ValueError("positive sandbox ledger bound required")
        self._max_tracked = max_tracked
        self._scope = scope
        self._mutex = Lock()
        self._stop = Event()
        self._completed = set()
        self._last_served = {}
        self._run_sequence = 0
        self._failure_streaks = {}
        self._retry_at = {}
        self._last_window_edge = None
        self._round = 0

    def stop(self):
        """Manual termination for this instance, including work already in flight."""
        self._stop.set()

    def run(self, windows: tuple[RuntimeWindow, ...], policy: ControlPolicy, limits: RoundLimits,
            jobs: Iterable[MaintenanceJob], *, mode: Literal["fixed", "ewma", "mpc"], now: datetime,
            lease_generation: int, lease_expires: float, current_generation: Callable[[], int | None],
            access_current: Callable[[], bool], visible: Callable[[MaintenanceJob], bool],
            probe: Callable[[MaintenanceJob], Finding], clock: Callable[[], float] = monotonic) -> MaintenanceReceipt | None:
        """Call a trusted, cooperative probe and publish only redacted in-memory results."""
        if type(lease_generation) is not int or lease_generation < 1 or not isfinite(lease_expires):
            raise ValueError("external lease generation and finite expiry required")
        if not self._mutex.acquire(blocking=False):
            return None
        try:
            return self._execute(windows, policy, limits, jobs, mode, absolute_time(now), lease_generation,
                                 lease_expires, current_generation, access_current, visible, probe, clock)
        finally:
            self._mutex.release()

    def _execute(self, windows, policy, limits, jobs, mode, now, generation, lease_expires,
                 current_generation, access_current, visible, probe, clock):
        started = clock()
        quota = maintenance_quota(windows, policy, now=now, mode=mode)
        deadline = min(started + limits.timeout_s, started + (quota.valid_until-now).total_seconds())
        empty = Resources(0, 0, 0)
        spent = empty
        findings = defaultdict(int)
        accepted = set()
        affected = []
        streaks = dict(self._failure_streaks)
        retries = dict(self._retry_at)
        last_served = dict(self._last_served)
        attempts = failures = 0

        def authority():
            return current_generation() == generation and clock() < lease_expires and access_current()

        def receipt(reason):
            if not authority() or not all(visible(job) for job in affected) or not authority():
                return None
            if reason not in ("cancelled", "timeout") and (self._stop.is_set() or clock() >= deadline):
                reason = "cancelled" if self._stop.is_set() else "timeout"
            if reason in ("cancelled", "timeout"):
                accepted.clear()
                findings.clear()
            else:
                self._completed.update(accepted)
                self._failure_streaks = streaks
                self._retry_at = retries
                self._last_served = last_served
                self._run_sequence += attempts
            summary = tuple((kind, finding, count) for (kind, finding), count in sorted(findings.items()))
            return MaintenanceReceipt(quota.correlation_id, quota.policy_version, generation, reason,
                                      quota.resources, spent, attempts, len(accepted), failures, summary)

        if not authority() or self._stop.is_set():
            return None
        window = windows[-1]
        edge = absolute_time(window.end)
        if edge > now or self._last_window_edge is not None and absolute_time(window.start) < self._last_window_edge:
            return None
        self._last_window_edge = edge
        self._round += 1
        if quota.status != "ready" or not quota.resources.cpu:
            # Missing telemetry also advances the watermark, fencing older usable quota.
            return MaintenanceReceipt(quota.correlation_id, quota.policy_version, generation,
                                      quota.status, quota.resources, empty, 0, 0, 0, ()) if authority() else None
        unique = {}
        iterator = iter(jobs)
        for index in range(limits.max_scan + 1):
            if not authority():
                return None
            if self._stop.is_set():
                return receipt("cancelled")
            if clock() >= deadline:
                return receipt("timeout")
            try:
                job = next(iterator)
            except StopIteration:
                break
            if not authority():
                return None
            if index == limits.max_scan:
                return receipt("scan_budget")
            if job.scope != self._scope or absolute_time(job.queued_at) > edge or not visible(job):
                continue
            key = job.key(policy.version)
            if key in unique and unique[key] != job:
                return receipt("conflicting_job")
            if key not in self._completed:
                unique[key] = job

        pending = list(unique.values())
        reason = "queue_drained"
        while pending:
            if not authority():
                return None
            if self._stop.is_set():
                return receipt("cancelled")
            if clock() >= deadline:
                return receipt("timeout")
            if attempts == limits.max_attempts:
                reason = "attempt_budget"
                break
            remaining = quota.resources.remaining_after(spent)
            available = [job for job in pending if job.cost.fits(remaining)
                         and retries.get(job.kind, 0) <= self._round]
            if not available:
                reason = "deferred"
                break
            job = min(available, key=lambda j: (last_served.get(j.group, -1), absolute_time(j.queued_at),
                                                j.kind.value, j.ref, j.revision))
            pending.remove(job)
            if (len(self._completed) + len(accepted) >= self._max_tracked
                    or job.group not in last_served and len(last_served) >= self._max_tracked):
                reason = "ledger_full"
                break
            if not visible(job):
                continue
            if not authority():
                return None
            if self._stop.is_set() or clock() >= deadline:
                return receipt("cancelled" if self._stop.is_set() else "timeout")
            spent += job.cost
            attempts += 1
            affected.append(job)
            last_served[job.group] = self._run_sequence + attempts
            try:
                finding = probe(job)
                if not isinstance(finding, Finding):
                    raise ValueError("maintenance probe must return a redacted finding")
            except Exception:
                failures += 1
                streaks[job.kind] = streaks.get(job.kind, 0) + 1
                if streaks[job.kind] >= limits.failure_limit:
                    retries[job.kind] = self._round + limits.cooldown_rounds + 1
                    streaks[job.kind] = 0
                continue
            if not authority() or not visible(job):
                return None
            streaks[job.kind] = 0
            findings[job.kind, finding] += 1
            accepted.add(job.key(policy.version))
        return receipt(reason)


def run_isolated_probe(database_path, payload, *, interrupted, deadline):
    """Hard-stop the U3 read-only subprocess at its lease or foreground boundary."""
    import json
    import subprocess
    import sys

    if interrupted() or monotonic() >= deadline:
        return None
    with subprocess.Popen(
        [sys.executable, "-B", "-m", "cognitive_memory.cognition.preview_worker", str(database_path)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as child:
        packet = json.dumps(payload).encode()
        try:
            while not interrupted() and monotonic() < deadline:
                try:
                    output, _ = child.communicate(packet, timeout=min(.05, max(.001, deadline - monotonic())))
                except subprocess.TimeoutExpired:
                    packet = None
                    continue
                if child.returncode != 0:
                    raise ValueError("preview_worker_failed")
                return json.loads(output)
            return None
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate()
