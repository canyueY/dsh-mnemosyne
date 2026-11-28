from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta

import pytest

from cognitive_memory.cognition.causal_review import (
    CausalHypothesis, LoggedDecision, evaluate_delayed_policy, review_causality,
)
from cognitive_memory.cognition.constrained_exploration import (
    Opportunity, Option, ProblemSpec, TransferRule, assess_transfer, exploration_candidates,
    pareto, propose_reframe, search_plan,
)
from cognitive_memory.cognition.reminder_sandbox import IntentEvent, ReminderIntent, ReminderSandbox

from test_cca5_remaining import allow, changing_grant
from test_cca5_mechanisms import AT, EARLIER, SCOPE


def hypothesis(parents=None, adjustment=()):
    graph = parents or {"X": (), "Y": ("X",)}
    return CausalHypothesis(
        SCOPE, "causal", {key: frozenset(value) for key, value in graph.items()}, "X", "Y",
        frozenset(adjustment), frozenset(graph),
        ("consistent_intervention", "causal_graph_complete", "measurement_valid", "positivity"),
        ("obs:s",), ("obs:c",), "experiment", "same exogenous conditions",
    )


def review(h, **kwargs):
    return review_causality(h, **(dict(scope=SCOPE, max_nodes=10, visible=allow, recheck=allow) | kwargs))


def test_causal_backdoor_unmeasured_confounder_and_post_treatment():
    graph = {"Z": (), "X": ("Z",), "Y": ("X", "Z"), "M": ("X",)}
    assert review(hypothesis(graph)).reason == "open_backdoor_path"
    identified = review(hypothesis(graph, adjustment=("Z",)))
    assert identified.status == "conditionally_identified" and identified.confidence is None
    assert identified.hypothesis.counter_refs == ("obs:c",) and identified.inferred
    assert review(replace(identified.hypothesis, observed=frozenset({"X", "Y"}))).status == "not_identified"
    assert review(hypothesis(graph, adjustment=("M",))).reason == "post_treatment_adjustment"
    assert review(replace(identified.hypothesis, assumptions=())).reason == "assumptions_unstated"
    assert review(identified.hypothesis, recheck=changing_grant()) is None
    with pytest.raises(ValueError, match="acyclic"):
        review(hypothesis({"X": ("Y",), "Y": ("X",)}))


def test_causal_conditioning_on_collider_opens_path():
    graph = {"X": ("A",), "Y": ("B", "X"), "A": (), "B": (), "C": ("A", "B")}
    assert review(hypothesis(graph)).status == "conditionally_identified"
    assert review(hypothesis(graph, adjustment=("C",))).reason == "open_backdoor_path"


def decision(ref, action):
    return LoggedDecision(SCOPE, ref, ref, "v1", "experiment", EARLIER, EARLIER, AT, AT, AT, (f"evidence:{ref}",), True, action,
                          {"a": 0.5, "b": 0.5}, float(action == "a"), 0.5, {"a": 1.0, "b": 0.0})


def estimate(rows, **kwargs):
    options = dict(review=review(hypothesis()), scope=SCOPE, strategy_version="v1", as_of=AT,
                   target={"a": 1.0, "b": 0.0}, visible=allow, recheck=allow, scan_limit=20,
                   min_samples=2, min_effective_samples=1, min_propensity=0.05)
    at = kwargs.get("as_of", AT)
    options["expected_mature_origins"] = frozenset(
        row.origin for row in rows if row.scope == SCOPE and row.observed and row.experiment_ref == "experiment"
        and row.strategy_version == "v1" and row.decision_recorded_at <= at and row.maturity_at <= at
    )
    return evaluate_delayed_policy(rows, **(options | kwargs))


def test_delayed_ope_ips_dr_maturity_and_provenance():
    first, second = decision("d1", "a"), decision("d2", "b")
    incomplete = replace(first, feedback_at=None, reward=None)
    assert estimate([incomplete, second])["reason"] == "mature_feedback_missing"
    assert estimate([first, second], as_of=AT-timedelta(seconds=1))["reason"] == "sample_count"
    result = estimate([first, second, replace(first, ref="copy"), replace(first, ref="simulated", observed=False)])
    assert result["n"] == 2 and result["ips"] == result["dr"] == 1
    assert result["deploy_allowed"] is False and "copy" in result["source_refs"]
    assert "simulated" not in result["source_refs"]
    assert estimate([first, second, replace(first, ref="conflict", reward=0.0)])["reason"] == "conflicting_source"
    assert estimate([first, second], recheck=changing_grant()) is None


def test_delayed_ope_overlap_strategy_scope_and_retraction_of_sources():
    a, b = decision("d1", "a"), decision("d2", "b")
    assert estimate([a, replace(b, strategy_version="v2")])["reason"] == "sample_count"
    assert estimate([a, replace(b, experiment_ref="other")])["reason"] == "sample_count"
    assert estimate([a, b], withdrawn_origins=frozenset({"d1"}))["reason"] == "sample_count"
    assert estimate([a, b, replace(a, origin="forged")])["reason"] == "conflicting_reference"
    assert estimate([a, replace(b, scope=replace(SCOPE, bank="foreign"))])["reason"] == "sample_count"
    assert estimate([a, b], visible=lambda ref: ref != "evidence:d1") is None
    unsupported = replace(b, behavior={"a": 0.0, "b": 1.0}, logged_propensity=1.0)
    assert estimate([a, unsupported])["reason"] == "no_overlap"
    assert estimate([a, replace(b, logged_propensity=0.1)])["reason"] == "propensity_mismatch"


def situation(budget=3):
    return ProblemSpec(SCOPE, "finish", SCOPE.subject, frozenset({"safe"}), frozenset({"done"}),
                       frozenset({"forbidden"}), frozenset({"safe"}),
                       frozenset({"a", "b", "risky", "query", "blocked", "novel"}), budget)


def option(name, *, cost=1, objectives=(1.0, 1.0), requires=(), adds=(), removes=()):
    return Option(name, cost, objectives, frozenset(requires), frozenset(adds), frozenset(removes))


def test_pareto_hard_constraints_tradeoffs_and_empty_set():
    rows = (option("a", objectives=(4, 1)), option("b", objectives=(1, 4)),
            option("risky", objectives=(9, 9), removes=("safe",)), option("foreign", objectives=(10, 10)))
    assert tuple(x.id for x in pareto(situation(), rows, permit=allow, recheck=allow)) == ("a", "b")
    assert pareto(situation(0), rows, permit=allow, recheck=allow) == ()
    assert pareto(situation(), rows, permit=allow, recheck=changing_grant()) is None


def test_bounded_plan_keeps_goal_and_reframe_requires_owner():
    rows = (option("a", adds=("prepared",)), option("b", requires=("prepared",), adds=("done",)),
            option("risky", cost=0, adds=("done", "forbidden")))
    problem = situation()
    plan = search_plan(problem, rows, max_expansions=2, permit=allow, recheck=allow)
    assert plan.actions == ("a", "b") and plan.goal == problem.goal and plan.cost == 2
    assert search_plan(problem, rows, max_expansions=1, permit=allow, recheck=allow).status == "budget_exhausted"
    assert search_plan(situation(1), rows, max_expansions=5, permit=allow, recheck=allow).status == "no_feasible_plan"
    proposal = propose_reframe(problem, obstacles=frozenset(), rationale="compare alternative framing",
                               authorized=allow, recheck=allow)
    assert proposal.original == problem and proposal.requires_owner_decision


def opportunity(**kwargs):
    q = Opportunity("query", "uncertainty", "thought", 1, 0.1, 0.01, 0.2, 1.0,
                    ({"a": 1.0, "b": 0.0}, {"a": 0.0, "b": 1.0}), (0.5, 0.5))
    return replace(q, **kwargs)


def explore(rows, **kwargs):
    options = dict(max_risk=0.1, max_candidates=10, seen=frozenset(), permit=allow, may_explore=allow, recheck=allow)
    return exploration_candidates(situation(), {"a": 0.5, "b": 0.5}, (option("a"), option("b")), rows,
                                  **(options | kwargs))


def test_evsi_cost_permissions_intervals_and_repeated_queries():
    q = opportunity()
    blocked = replace(q, id="blocked", boundary="external")
    result = explore((q, blocked), may_explore=lambda _, boundary: boundary == "thought")
    assert len(result) == 1 and result[0].evsi_interval == pytest.approx((0.4, 0.4))
    assert explore((q,), seen=frozenset({"query"})) == ()
    assert explore((replace(q, risk=0.5),)) == ()
    assert explore((replace(q, cost=3),)) == ()
    assert explore((q,), recheck=changing_grant()) is None
    with pytest.raises(ValueError, match="inconsistent"):
        explore((replace(q, signal_probabilities=(0.9, 0.1)),))
    unknown = replace(q, posteriors=(q.posteriors[0], {"a": 0.5, "b": 0.5}), signal_probabilities=None)
    assert explore((unknown,)) == ()
    novelty = replace(unknown, id="novel", channel="novelty")
    assert explore((novelty,))[0].evsi_interval == pytest.approx((-0.1, 0.4))


def test_transfer_checks_structure_causal_requirements_and_known_failures():
    rule = TransferRule("v4", SCOPE, ("ev",), frozenset({"same-schema"}),
                        frozenset({"independent"}), frozenset({"shift"}))
    args = dict(structure=rule.required_structure, causal_preconditions=rule.causal_preconditions,
                active_failures=frozenset(), source_visible=allow, may_transfer=allow, recheck=allow)
    target = replace(SCOPE, context=(("room", "new"),))
    assert assess_transfer(rule, target, **args) == "candidate"
    assert assess_transfer(rule, target, **(args | dict(causal_preconditions=frozenset()))) == "negative_transfer_risk"
    assert assess_transfer(rule, target, **(args | dict(active_failures=frozenset({"shift"})))) == "negative_transfer_risk"
    assert assess_transfer(rule, target, **(args | dict(recheck=changing_grant()))) is None


def sandbox():
    return ReminderSandbox(ReminderIntent(SCOPE, "intent", SCOPE.subject, "trigger", "grant",
                           frozenset({"dep"}), EARLIER, AT+timedelta(days=1)))


def dispatch(box, **kwargs):
    options = dict(now=AT, expected_revision=0, scope=SCOPE, cancel=False,
                   event=IntentEvent(SCOPE, "occasion", "trigger", EARLIER, AT),
                   event_visible=allow, authorized=allow, dependencies_ready=allow, recheck=allow)
    return box.transition(**(options | kwargs))


def history(box, **kwargs):
    return box.receipt_history(**(dict(scope=SCOPE, authorized=allow, event_visible=allow, recheck=allow) | kwargs))


def test_reminder_idempotency_concurrent_retry_and_cancel_cas():
    box = sandbox()
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = tuple(pool.map(lambda _: dispatch(box), range(12)))
    assert len(set(receipts)) == 1 and receipts[0].status == "reminder_ready"
    assert len(history(box)) == 1
    assert dispatch(box, cancel=True, event=None) is None
    assert dispatch(box, cancel=True, event=None, expected_revision=1).status == "cancelled"
    assert dispatch(box, expected_revision=2).status == "cancelled"
    assert len(history(box)) == 2


def test_reminder_expiry_late_event_scope_revocation_and_recovery():
    box = sandbox()
    assert dispatch(box, scope=replace(SCOPE, bank="foreign")) is None
    assert dispatch(box, now=EARLIER).status == "pending"
    assert dispatch(box, dependencies_ready=lambda _: False).status == "pending"
    assert dispatch(box, recheck=changing_grant()) is None and history(box) == ()
    assert dispatch(box).status == "reminder_ready"
    assert history(box, event_visible=lambda _: False) is None
    assert dispatch(box, expected_revision=1, event=None, now=AT+timedelta(days=1)).status == "expired"


def test_paired_counterfactual_is_simulated_and_preserves_shared_exogenous_values():
    from cognitive_memory.cognition.causal_review import simulate_counterfactual

    graph = {"Z": (), "X": ("Z",), "Y": ("Z", "X")}
    reviewed = review(hypothesis(graph))
    args = dict(scope=SCOPE, treatment_values=(1.0, 0.0), intercepts_and_noise={"Z": 3, "X": 1, "Y": 2},
                coefficients={"Z": {}, "X": {"Z": 4}, "Y": {"Z": 8, "X": 0.5}}, visible=allow, recheck=allow)
    result = simulate_counterfactual(reviewed, **args)
    assert (result.hypothetical, result.reference) == (26.5, 26.0)
    assert result.observation_eligible is False and result.experiment_ref == "experiment"
    assert simulate_counterfactual(reviewed, **(args | dict(recheck=changing_grant()))) is None


def test_reminder_failure_before_recording_can_retry_without_repeat():
    box = sandbox()
    def unavailable(_):
        raise RuntimeError("synthetic dependency failure")
    with pytest.raises(RuntimeError):
        dispatch(box, dependencies_ready=unavailable)
    assert history(box) == ()
    assert dispatch(box).revision == 1 and dispatch(box).revision == 1
    assert len(history(box)) == 1
