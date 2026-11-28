from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Event

from cognitive_memory.cognition.runtime_control import Resources, maintenance_quota
from cognitive_memory.cognition.maintenance_sandbox import Finding
from test_cca7_isolated import POLICY, ZERO, job, run, sandbox, window


def test_ewma_cannot_carry_relaxed_quota_into_burst_or_missing_sample():
    calm = [window(i) for i in range(5)]
    peak = window(5, foreground=Resources(15, 20, 25), foreground_p95_ms=54)
    assert maintenance_quota((*calm, peak), POLICY, now=peak.end, mode="ewma").resources.cpu == 1
    gap = window(6, foreground=None)
    assert maintenance_quota((*calm, peak, gap), POLICY, now=gap.end, mode="ewma").resources == ZERO
    restored = window(7)
    assert maintenance_quota((*calm, peak, gap, restored), POLICY, now=restored.end, mode="ewma") == (
        maintenance_quota((restored,), POLICY, now=restored.end, mode="ewma")
    )


def test_missing_window_fences_older_quota_even_if_age_limit_has_not_elapsed():
    s = sandbox()
    older = window()
    newer = window(1, foreground=None)
    policy = replace(POLICY, max_sample_age=timedelta(seconds=4))
    assert run(s, [], telemetry=newer, policy=policy).stop_reason == "missing_or_stale"
    assert run(s, [job("old")], telemetry=older, now=newer.end, policy=policy) is None
    assert run(s, [job("new")], tick=2, policy=policy).completed == 1


def test_continuously_feasible_group_has_a_turn_amid_burst_and_outages():
    s = sandbox()
    seen = []
    pending = [job("quiet", group="quiet")]
    for tick in range(9):
        pending.extend(job(f"busy-{tick}-{i}", group="busy") for i in range(4))
        row = window(tick, foreground=None if tick in (1, 2, 4) else Resources(15, 10, 10), foreground_p95_ms=55)
        result = run(s, pending, telemetry=row, mode="ewma",
                     probe=lambda j: seen.append((tick,j.group)) or Finding.CLEAR)
        assert result is not None
    assert seen[:2] == [(0, "busy"), (3, "quiet")]


def test_lease_expiring_exactly_at_probe_boundary_discards_result():
    t = [10.0]
    s = sandbox()
    def probe(_):
        t[0] = 10.25
        return Finding.CLEAR
    assert run(s, [job("x")], lease_expires=10.25, clock=lambda: t[0], probe=probe) is None
    assert run(s, [job("x")], tick=1).completed == 1


def test_revocation_during_queue_loading_stops_before_next_read_or_probe():
    ready, release, revoked = Event(), Event(), Event()
    inspected = []
    def rows():
        ready.set()
        assert release.wait(4)
        yield job("x")
        raise AssertionError("read after grant revocation")
    s = sandbox()
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(run, s, rows(), access_current=lambda: not revoked.is_set(),
                              probe=lambda row: inspected.append(row) or Finding.CLEAR)
        try:
            assert ready.wait(4)
            revoked.set()
        finally:
            release.set()
        assert pending.result(timeout=4) is None
    assert not inspected
