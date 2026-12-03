from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from cognitive_memory.cognition.change_point_review import ChangeMonitor
from cognitive_memory.cognition.complementary_learning import Experience, encode, induct
from cognitive_memory.cognition.revision_proposals import ClaimShape, prediction_review, schema_route, structured_review
from cognitive_memory.cognition.selective_replay import ReplayDraft, ReplayJob, ReplayPolicy, ReplayTag, replay
from cognitive_memory.events.segmentation import GaussianBOCPD
from cognitive_memory.strategy.fencing import WorkerLeaseManager
from test_consolidation_round import service

AT = datetime(2026, 11, 28, tzinfo=timezone.utc)


def policy(**updates):
    base = ReplayPolicy("exp-1", {ReplayTag.CONFLICT: 4, ReplayTag.OUTCOME: 1},
                        .1, .5, True, 8, 8, 16, 2, 2, 30)
    return replace(base, **updates)


def run(items, cfg=None, **kwargs):
    options = dict(visible=lambda _: True, lease_current=lambda: True,
                   executor=lambda job: ReplayDraft(job.ref, "replay"))
    return replay(items, cfg or policy(), **(options | kwargs))


def test_fair_replay_deduplicates_and_preserves_priority_within_group():
    a = ReplayJob("a", 1, "left", frozenset({ReplayTag.CONFLICT}))
    b = replace(a, ref="b")
    c = ReplayJob("c", 1, "right", frozenset({ReplayTag.OUTCOME}))
    rows = [b, c, a, a]
    result = run(rows)
    assert [draft.source for draft in result.drafts] == ["a", "c", "b"]
    assert [draft.source for draft in run(rows, policy(fair=False)).drafts] == ["a", "b", "c"]
    assert run(rows, completed=result.completed).attempts == 0
    assert run([replace(a, revision=2)], completed=result.completed).attempts == 1
    with pytest.raises(ValueError, match="conflicting"):
        run([a, replace(a, group="right")])


def test_replay_retries_count_against_budget_and_trip_circuit():
    job = ReplayJob("a", 1, "left", frozenset(), cost=2)
    attempts = []
    def failing(row):
        attempts.append(row)
        raise RuntimeError("simulated")
    result = run([job], executor=failing)
    assert result.stop_reason == "circuit_open" and result.spent == 4 and not result.completed
    assert len(attempts) == 2
    attempts.clear()
    assert run([job], policy(budget=3), executor=failing).attempts == 1
    assert not run([job], executor=lambda row: ReplayDraft(row.ref, "no", "fact")).drafts
    assert run([job], visible=lambda _: False).attempts == 0
    assert run([job], cancelled=lambda: True).stop_reason == "cancelled"
    assert run([job, replace(job, ref="b")], policy(max_scan=1)).stop_reason == "scan_budget"


def test_cooperative_deadline_discards_unfinished_draft():
    timeline = iter([0, 0, 0, 31])
    result = run([ReplayJob("a", 1, "group", frozenset())], clock=lambda: next(timeline))
    assert result.stop_reason == "timeout" and result.spent == 1 and not result.drafts


def test_replay_revokes_output_when_real_temporary_worker_lease_changes(service):
    leases = WorkerLeaseManager(service.db)
    old = leases.acquire(worker_id="old", resource="cca3-review")
    def current():
        return leases.get("cca3-review")["generation"] == old["generation"]
    def rotate(job):
        leases.acquire(worker_id="new", resource="cca3-review")
        return ReplayDraft(job.ref, "proposal")
    result = run([ReplayJob("a", 1, "group", frozenset())], lease_current=current, executor=rotate)
    assert result.stop_reason == "stale_lease" and not result.completed and not result.drafts


def test_slow_induction_groups_origins_and_preserves_counterevidence():
    base = encode(Experience("a", "origin", "kitchen", "tool", True, AT))
    same = [replace(base, observation_ref=str(i)) for i in range(10)]
    counter = replace(base, observation_ref="counter", origin="contrary", supports=False)
    future = replace(base, observation_ref="future", origin="future", occurred_at=AT + timedelta(days=1))
    synthetic = replace(base, observation_ref="sim", origin="sim", synthetic=True)
    kwargs = dict(as_of=AT, min_independent_support=2, max_observations=20)
    assert induct([*same, counter, future, synthetic], **kwargs) == ()
    independent = replace(base, observation_ref="b", origin="independent")
    assert induct([*same, independent, counter, future, synthetic], **kwargs)[0].counter_origins == {"contrary"}
    ambiguous = replace(counter, origin="origin")
    assert induct([*same, independent, ambiguous], **kwargs) == ()


def test_prediction_correction_and_structured_change_do_not_emit_truth():
    assert prediction_review(correction=True).reason == "explicit_correction"
    assert prediction_review(observation=7, prediction=0, variance=1, max_nll=3) is None
    args = dict(prediction=0, variance=1, max_nll=3, calibrated_model="frozen-v1")
    assert prediction_review(observation=.1, **args) is None
    assert prediction_review(observation=4, **args).surprise == pytest.approx(8.9189385)
    previous = ClaimShape("entity", "likes", "project", True, "tea", "t1")
    assert structured_review(previous, replace(previous, time_key="t2", polarity=False)) is None
    assert structured_review(previous, replace(previous, polarity=False)).kind == "hypothesis"


@pytest.mark.parametrize("updates,route", [
    ({}, "MERGE"), ({"applicability_changed": True}, "UPDATE"),
    ({"target": None, "novel": True}, "CREATE"),
    ({"counter": frozenset({"b"})}, "DEFER"),
    ({"entity_compatible": None}, "DEFER"), ({"loss_notes": ()}, "DEFER"),
])
def test_schema_routes_are_proposals_with_separate_semantics(updates, route):
    args = dict(target="s1", entity_compatible=True, time_compatible=True, novel=False,
                applicability_changed=False, support=frozenset({"a", "b"}), counter=frozenset(),
                refs=("obs1", "obs2"), min_support=2, loss_notes=("retain original refs",))
    result = schema_route(**(args | updates))
    assert result.route == route and result.kind == "hypothesis" and result.source_refs == ("obs1", "obs2")


@pytest.mark.parametrize("series,event", [
    ([5, 5, 5, 5], "sustained"), ([5, 0, 0, 0], "temporary"),
])
def test_change_monitor_distinguishes_transient_from_sustained(series, event):
    detector = GaussianBOCPD(hazard=.05, prior_mean=0, prior_variance=9, noise_variance=.25, max_run=64)
    monitor = ChangeMonitor(detector, reference=0, distance=2, threshold=.5, sustained_count=3)
    out = [monitor.update(str(i), v) for i, v in enumerate([0]*20 + series)]
    assert [x.classification for x in out if x] == ["pending", event]
    assert monitor.update("switch", 0, context_switched=True).classification == "context_switch"
