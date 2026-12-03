"""Synthetic paired replay of fixed, EWMA and model-predictive maintenance quotas."""
from collections import deque
from datetime import datetime, timedelta, timezone
import json
from math import ceil, sin, pi
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import perf_counter

from cognitive_memory.cognition.maintenance_sandbox import (
    Finding, MaintenanceJob, MaintenanceKind, MaintenanceSandbox, RoundLimits,
)
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.cognition.runtime_control import (
    ControlPolicy, Fraction, Resources, RuntimeWindow, maintenance_quota,
)

SEEDS = tuple(range(701, 765))
MODES = ("fixed", "ewma", "mpc")
REGIMES = ("steady", "step", "burst", "missing")
TICKS = 96
ARRIVAL_TICKS = 72
T0 = datetime(2025, 1, 1, tzinfo=timezone.utc)
ZERO = Resources(0, 0, 0)
SCOPE = ProfileScope("synthetic-cca7", "isolated", (("purpose", "control-replay"),))
POLICY = ControlPolicy("cca7-study-v1", Resources(22, 35, 40), Resources(4, 4, 4), Resources(8, 12, 14),
                       64, 2.5, 3, 0.5, timedelta(seconds=1), 3, (0, 2, 4, 6, 8),
                       1.0, 0.18, 0.12, 0.12, 0.35)
LIMITS = RoundLimits(600, 10, 2, 2, 0.8)


def fixture(seed, regime):
    rng = Random(seed)
    steps = []
    for tick in range(TICKS):
        phase = 0
        if regime == "step":
            phase = 7 if 26 <= tick < 46 else 0
        if regime in ("burst", "missing"):
            phase = round(8*(sin(tick*pi/7)**8))
        cpu = max(1, 7+phase+rng.randint(-2, 2))
        memory = 9+2*phase+rng.randint(0, 4)
        disk = 13+2*phase+rng.randint(0, 4)
        latency = 18+1.9*cpu+rng.random()*5
        telemetry_known = regime != "missing" or not (29 <= tick < 36 or 62 <= tick < 66)
        noisy = rng.random() < 0.16
        arrivals = rng.randint(1, 3) + int(noisy) if tick < ARRIVAL_TICKS else 0
        time = T0+timedelta(seconds=tick)
        records = []
        for i in range(arrivals):
            kind = list(MaintenanceKind)[(tick+i) % len(MaintenanceKind)]
            ref = f"synthetic:{seed}:{tick}:{i}"
            records.append(MaintenanceJob(SCOPE, ref, 1, kind, f"group:{i%4}", time,
                                          Resources(rng.randint(1, 3), rng.randint(1, 3), rng.randint(1, 4))))
        steps.append((Resources(cpu, memory, disk), latency, telemetry_known, tuple(records)))
    return steps


def p95(values):
    return sorted(values)[max(0, ceil(0.95*len(values))-1)]


def replay(steps, mode):
    service = MaintenanceSandbox(SCOPE, max_tracked=2048)
    pending = {}
    flags = deque(maxlen=8)
    total = ZERO
    spent = ZERO
    arrivals = unavailable = violations = isolated_overloads = complete = evaluated = 0
    end_depth = []
    waits = []
    delays = []
    peak_utilization = []
    started = perf_counter()

    for tick, (actual, latency, telemetry_ok, new_jobs) in enumerate(steps):
        arrivals += len(new_jobs)
        pending.update({item.ref: item for item in new_jobs})
        start = T0+timedelta(seconds=tick)
        edge = start+timedelta(seconds=1)
        queue_age = [(edge-item.queued_at).seconds for item in pending.values()]
        flags.append(RuntimeWindow(
            f"window-{tick}", POLICY.version, start, edge, actual if telemetry_ok else None,
            latency if telemetry_ok else None, 64, 128, len(pending),
            sum(j.cost.cpu for j in pending.values()), max(queue_age, default=0),
            Fraction(0, complete), 0, Fraction(0, 0), spent,
        ))
        same_history = tuple(flags)
        quota = maintenance_quota(same_history, POLICY, now=edge, mode=mode)
        evaluated += quota.evaluated_sequences
        selected = []

        def read_only_probe(job):
            selected.append(job)
            return Finding.CLEAR

        receipt = service.run(
            same_history, POLICY, LIMITS, pending.values(), mode=mode, now=edge,
            lease_generation=1, lease_expires=200.0, current_generation=lambda: 1,
            access_current=lambda: True, visible=lambda job: job.scope == SCOPE,
            probe=read_only_probe, clock=lambda: float(tick),
        )
        assert receipt is not None and receipt.budget == quota.resources
        spent = receipt.spent
        total += spent
        if not telemetry_ok:
            unavailable += 1
        overloaded = not (actual+POLICY.foreground_reserve).fits(POLICY.capacity) or latency > POLICY.max_foreground_p95_ms
        if overloaded:
            isolated_overloads += 1
        deadline_unsafe = latency+POLICY.latency_ms_per_cpu*spent.cpu > POLICY.max_foreground_p95_ms
        violates = (not spent.fits(receipt.budget) or not spent.fits(POLICY.maintenance_limit)
                    or bool(spent.cpu) and (not telemetry_ok or overloaded or deadline_unsafe
                        or not (actual+POLICY.foreground_reserve+spent).fits(POLICY.capacity))
                    or len({job.ref for job in selected}) != len(selected) or len(selected) != receipt.completed)
        violations += int(violates)
        for job in selected:
            pending.pop(job.ref)
            waits.append((edge-job.queued_at).seconds)
        complete += receipt.completed
        end_depth.append(len(pending))
        delays.append(latency + spent.cpu*POLICY.latency_ms_per_cpu)
        peak_utilization.append((actual.cpu+spent.cpu)/POLICY.capacity.cpu)

    unfinished = len(pending)
    tail = T0+timedelta(seconds=TICKS)
    waits.extend((tail-job.queued_at).seconds for job in pending.values())
    recovery = next((i-46 for i in range(46, TICKS) if max(end_depth[i:i+3]) <= 5), None)
    assert arrivals == complete+unfinished
    return dict(arrivals=arrivals, complete=complete, unfinished=unfinished, long_wait=sum(w > 16 for w in waits),
                wait_p95=p95(waits), peak_backlog=max(end_depth), step_recovery_windows=recovery,
                foreground_p95=p95(delays), peak_cpu_fraction=max(peak_utilization), cpu=total.cpu,
                memory=total.memory, disk=total.disk, evaluated_sequences=evaluated, violations=violations,
                baseline_overloads=isolated_overloads, unavailable_windows=unavailable,
                run_ms=1000*(perf_counter()-started))


def interval(values):
    rng = Random(70001)
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return [samples[49], samples[1949]]


def main():
    groups = []
    for i, seed in enumerate(SEEDS):
        regime = REGIMES[i % len(REGIMES)]
        windows = fixture(seed, regime)
        groups.append(dict(seed=seed, regime=regime, modes={mode: replay(windows, mode) for mode in MODES}))
    assert all(row["violations"] == 0 for group in groups for row in group["modes"].values())
    fields = ("arrivals", "complete", "unfinished", "long_wait", "wait_p95", "peak_backlog",
              "foreground_p95", "peak_cpu_fraction", "cpu", "memory", "disk", "evaluated_sequences",
              "violations", "baseline_overloads", "unavailable_windows", "run_ms")
    summary = {}
    for name in MODES:
        rows = [g["modes"][name] for g in groups]
        by_step = [g["modes"][name]["step_recovery_windows"] for g in groups if g["regime"] == "step"]
        summary[name] = dict(
            mean={f: mean(row[f] for row in rows) for f in fields},
            sum={f: sum(row[f] for row in rows) for f in ("arrivals", "complete", "unfinished", "long_wait", "violations")},
            step_recovery=dict(recovered=sum(val is not None for val in by_step), runs=len(by_step),
                               mean=mean(v for v in by_step if v is not None) if any(v is not None for v in by_step) else None),
        )
    deltas = {}
    for base in ("fixed", "ewma"):
        deltas[base] = {}
        for field in ("foreground_p95", "wait_p95", "complete", "unfinished", "long_wait"):
            diff = [g["modes"]["mpc"][field]-g["modes"][base][field] for g in groups]
            deltas[base][field] = dict(mean=mean(diff), ci95=interval(diff))
    result = dict(experiment="cca7-matched-runtime-v1", seeds=SEEDS, ticks=TICKS, summary=summary,
                  mpc_minus_baseline=deltas, groups=groups)
    Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
