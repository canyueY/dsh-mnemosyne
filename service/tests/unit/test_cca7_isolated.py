from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest

from cognitive_memory.cognition.maintenance_sandbox import (
    Finding, MaintenanceJob, MaintenanceKind, MaintenanceSandbox, RoundLimits,
)
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.cognition.runtime_control import (
    ControlPolicy, Fraction, Resources, RuntimeWindow, maintenance_quota,
)
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.fencing import WorkerLeaseManager


ZERO = Resources(0, 0, 0)
EPOCH = datetime(2025, 1, 1, tzinfo=timezone.utc)
SCOPE = ProfileScope("synthetic", "synthetic-bank", (("use", "cca7"),))

POLICY = ControlPolicy("v1", Resources(20, 30, 40), Resources(4, 4, 4), Resources(8, 12, 14),
                       60, 3, 4, 0.5, timedelta(seconds=1), 3, (0, 2, 4, 6, 8),
                       1.0, 0.2, 0.05, 0.15, 0.12)
LIMITS = RoundLimits(20, 10, 1, 1, 0.5)


def window(tick=0, **kwargs):
    start = EPOCH+timedelta(seconds=tick)
    data = dict(correlation_id=f"tick-{tick}", policy_version=POLICY.version,
                start=start, end=start+timedelta(seconds=1), foreground=Resources(5, 10, 12),
                foreground_p95_ms=25, context_used=80, context_limit=100, queue_depth=10, queue_cpu=12,
                oldest_wait_ticks=3, failures=Fraction(0, 2), conflicts=2,
                retrieval_coverage=Fraction(3, 5), maintenance_spend=ZERO)
    return RuntimeWindow(**(data | kwargs))


def job(ref, **kwargs):
    data = dict(scope=SCOPE, ref=ref, revision=1, kind=MaintenanceKind.REPLAY, group="g1",
                queued_at=EPOCH, cost=Resources(1, 1, 1))
    return MaintenanceJob(**(data | kwargs))


def sandbox():
    return MaintenanceSandbox(SCOPE, max_tracked=100)


def run(s, rows, *, tick=0, telemetry=None, **kwargs):
    row = telemetry or window(tick)
    args = dict(policy=POLICY, limits=LIMITS, mode="fixed", now=row.end,
                lease_generation=1, lease_expires=100.0, current_generation=lambda: 1,
                access_current=lambda: True, visible=lambda _: True, probe=lambda _: Finding.REVIEW,
                clock=lambda: 10.0)
    return s.run((row,), jobs=rows, **(args | kwargs))


def test_telemetry_absent_denominator_and_redacted_structural_fields():
    assert Fraction(0, 0).rate is None
    assert window().retrieval_coverage.rate == 0.6
    assert window(foreground=None).foreground is None
    for kwargs in (dict(policy_version="o@local"), dict(foreground_p95_ms=float("nan")),
                   dict(queue_depth=0, queue_cpu=4), dict(context_used=-1)):
        with pytest.raises(ValueError):
            window(**kwargs)
    with pytest.raises(ValueError):
        Fraction(5, 3)
    with pytest.raises(ValueError):
        Resources(1.0, 1, 1)


@pytest.mark.parametrize("mode", ["fixed", "ewma", "mpc"])
def test_every_controller_obeys_caps_and_protects_foreground(mode):
    high = window(foreground=Resources(14, 25, 34), foreground_p95_ms=55)
    assert maintenance_quota((high,), POLICY, now=high.end, mode=mode).resources.cpu <= 1
    for row in (window(context_used=101), window(foreground=Resources(2, 29, 1)),
                window(foreground=Resources(2, 1, 38)), window(foreground_p95_ms=60)):
        quota = maintenance_quota((row,), POLICY, now=row.end, mode=mode)
        assert quota.resources == ZERO and quota.status == "foreground_protected"
    row = window()
    assert maintenance_quota((row,), POLICY, now=row.end+timedelta(seconds=1), mode=mode).status == "missing_or_stale"
    assert maintenance_quota((replace(row, queue_depth=None),), POLICY, now=row.end, mode=mode).resources == ZERO


def test_mpc_history_bounded_gap_resets_and_overlap_rejected():
    one = window(0, foreground=Resources(15, 15, 15), foreground_p95_ms=58)
    three = window(2)
    lagged = maintenance_quota((one, three), POLICY, now=three.end, mode="mpc")
    assert lagged == maintenance_quota((three,), POLICY, now=three.end, mode="mpc")
    assert 1 <= lagged.evaluated_sequences <= len(POLICY.levels)**POLICY.horizon
    with pytest.raises(ValueError, match="overlapping"):
        maintenance_quota((one, one), POLICY, now=one.end, mode="mpc")
    with pytest.raises(ValueError):
        replace(POLICY, horizon=100)


def test_read_only_maintenance_kinds_idempotency_and_safe_telemetry():
    s = sandbox()
    seen = []
    rows = [job(f"private-{i}", kind=kind, group=kind.value) for i, kind in enumerate(MaintenanceKind)]
    report = run(s, rows[:4], probe=lambda row: seen.append(row.kind) or Finding.REVIEW)
    assert report.completed == 4 and report.spent == Resources(4, 4, 4)
    assert set(seen) == {row.kind for row in rows[:4]}
    assert "private-" not in repr(asdict(report)) and SCOPE.bank not in repr(asdict(report))
    assert run(s, rows) is None
    next_report = run(s, rows, tick=1)
    assert next_report.completed == 4
    assert {x[0] for x in next_report.findings} == {row.kind for row in rows[4:]}
    assert run(s, rows, tick=2).completed == 0
    changed = replace(rows[0], revision=2)
    assert run(s, [changed], tick=3).completed == 1


def test_scheduler_filters_scope_bounds_and_avoids_cost_in_no_budget_branch():
    s = sandbox()
    def should_not_iterate():
        raise AssertionError("input was read on protected foreground")
        yield
    assert run(s, should_not_iterate(), telemetry=window(foreground=None)).attempts == 0
    heavy = job("heavy", cost=Resources(2, 13, 1))
    future = job("future", queued_at=window().end+timedelta(seconds=2))
    foreign = job("outside", scope=replace(SCOPE, bank="different"))
    row = job("allowed")
    assert run(s, [heavy, future, foreign, row], tick=1, visible=lambda r: r.scope == SCOPE).completed == 1
    limits = replace(LIMITS, max_scan=1)
    assert run(s, [job("new1"), job("new2")], tick=2, limits=limits).stop_reason == "scan_budget"
    assert run(s, [job("a"), job("a", kind=MaintenanceKind.CONFLICT)], tick=3).stop_reason == "conflicting_job"


def test_group_fairness_across_rounds_under_a_busy_old_group():
    s = sandbox()
    one = replace(POLICY, fixed_cpu=1)
    seen = []
    many = [job(f"hot-{i}", group="hot") for i in range(8)]
    other = job("cold", group="cold", queued_at=EPOCH+timedelta(milliseconds=500))
    for t in range(2):
        run(s, [*many, other], tick=t, policy=one, probe=lambda row: seen.append(row.group) or Finding.CLEAR)
    assert seen == ["hot", "cold"]


def test_breaker_isolated_by_kind_and_cooldown_retries_next_eligible_round():
    s = sandbox()
    seen = []
    def probe(row):
        seen.append(row.ref)
        if row.kind is MaintenanceKind.REPLAY:
            raise RuntimeError("private internal exception")
        return Finding.CLEAR
    rows = [job("bad", group="first"), job("same-kind", group="first"), job("other", kind=MaintenanceKind.INDEX)]
    first = run(s, rows, probe=probe)
    assert first.failures == 1 and first.completed == 1 and len(seen) == 2
    assert "private internal" not in repr(first)
    assert run(s, rows, tick=1, probe=probe).attempts == 0
    assert run(s, rows, tick=2, probe=probe).failures == 1


def test_timeout_drops_drafts_and_manual_stop_stops_in_flight():
    instant = [10.0]
    def clock():
        return instant[0]
    def slow(_):
        instant[0] += 1
        return Finding.REVIEW
    s = sandbox()
    result = run(s, [job("slow")], clock=clock, probe=slow)
    assert result.stop_reason == "timeout" and result.attempts == 1 and result.completed == 0
    assert run(s, [job("slow")], tick=1).completed == 1
    stopped = sandbox()
    result = run(stopped, [job("stopped")], probe=lambda _: stopped.stop() or Finding.PROPOSAL)
    assert result.stop_reason == "cancelled" and result.findings == ()
    assert run(stopped, [], tick=1) is None


@pytest.mark.parametrize("race", ["lease", "grant", "source"])
def test_concurrent_revoke_overlapping_round_and_recovery(race):
    s = sandbox()
    entered, advance, revoked = Event(), Event(), Event()
    def blocked(_):
        entered.set()
        assert advance.wait(4)
        return Finding.REVIEW
    kwargs = dict(current_generation=lambda: 2 if race == "lease" and revoked.is_set() else 1,
                  access_current=lambda: not (race == "grant" and revoked.is_set()),
                  visible=lambda _: not (race == "source" and revoked.is_set()))
    rows = [job("a")]
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(run, s, rows, probe=blocked, **kwargs)
        try:
            assert entered.wait(4)
            assert run(s, rows) is None
            revoked.set()
        finally:
            advance.set()
        assert pending.result(timeout=4) is None
    assert run(s, rows) is None
    assert run(s, rows, tick=1).completed == 1


def test_existing_worker_fence_in_a_temporary_sqlite_bank(tmp_path):
    manager = WorkerLeaseManager(Database(tmp_path/"cca7.sqlite"))
    first = manager.acquire(worker_id="first", resource="cca7")
    def generation():
        return manager.get("cca7")["generation"]
    def swap(_):
        manager.acquire(worker_id="second", resource="cca7")
        return Finding.CLEAR
    s = sandbox()
    assert run(s, [job("a")], lease_generation=first["generation"], current_generation=generation, probe=swap) is None
    assert run(s, [job("a")], tick=1, lease_generation=generation(), current_generation=generation).completed == 1


def test_lease_timeout_and_ledger_cap():
    s = MaintenanceSandbox(SCOPE, max_tracked=1)
    assert run(s, [job("a")], lease_expires=10.0) is None
    assert run(s, [job("a"), job("b")]).stop_reason == "ledger_full"
    assert run(s, [job("a"), job("b")], tick=1).attempts == 0


def test_all_eight_probe_types_feed_scheduler_without_facts_or_payloads():
    from cognitive_memory.cognition.maintenance_probes import (
        ConflictInput, ExperimentInput, ExpiryInput, IndexInput, LineageInput, ProbeInput,
        ReplayInput, SchemaInput, StrategyInput, inspect_snapshot,
    )
    from cognitive_memory.cognition.selective_replay import ReplayTag

    sample = {
        MaintenanceKind.REPLAY: ReplayInput(frozenset({ReplayTag.CONFLICT})),
        MaintenanceKind.LINEAGE: LineageInput(frozenset({"hidden-source"}), frozenset()),
        MaintenanceKind.CONFLICT: ConflictInput(frozenset({True, False})),
        MaintenanceKind.EXPIRY: ExpiryInput(EPOCH+timedelta(seconds=1)),
        MaintenanceKind.SCHEMA: SchemaInput(frozenset({"critical-slot"}), frozenset(), frozenset()),
        MaintenanceKind.INDEX: IndexInput(Fraction(0, 0), "old", "new"),
        MaintenanceKind.STRATEGY: StrategyInput(ExpiryInput(None, True), "first", "second"),
        MaintenanceKind.EXPERIMENT: ExperimentInput(8, 5, True, True),
    }
    jobs = [job(f"ref-{index}", kind=kind, group=kind.value) for index, kind in enumerate(sample)]
    def probe(row):
        return inspect_snapshot(row, ProbeInput(SCOPE, row.ref, row.revision, sample[row.kind]), as_of=window().end)
    result = run(sandbox(), jobs, policy=replace(POLICY, fixed_cpu=8), probe=probe)
    assert result.completed == 8 and result.failures == 0
    statuses = {kind: finding for kind, finding, _ in result.findings}
    assert {kind for kind, finding in statuses.items() if finding == Finding.PROPOSAL} == {
        MaintenanceKind.REPLAY, MaintenanceKind.EXPERIMENT,
    }
    assert set(statuses.values()) == {Finding.REVIEW, Finding.PROPOSAL}
    assert "hidden-source" not in repr(result) and "critical-slot" not in repr(result)
    with pytest.raises(ValueError):
        inspect_snapshot(jobs[0], ProbeInput(SCOPE, jobs[0].ref, 2, sample[jobs[0].kind]), as_of=EPOCH)
