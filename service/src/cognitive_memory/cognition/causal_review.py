"""Offline causal hypotheses and delayed evaluation of logged decisions."""
from dataclasses import dataclass
from datetime import datetime
from graphlib import CycleError, TopologicalSorter
from math import isfinite
from types import MappingProxyType
from typing import Callable, Iterable, Mapping

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time
from cognitive_memory.strategy.evaluation import evaluate_policy


@dataclass(frozen=True)
class CausalHypothesis:
    scope: ProfileScope
    ref: str
    parents: Mapping[str, frozenset[str]]
    treatment: str
    outcome: str
    adjustment: frozenset[str]
    observed: frozenset[str]
    assumptions: tuple[str, ...]
    support_refs: tuple[str, ...]
    counter_refs: tuple[str, ...]
    experiment_ref: str
    counterfactual_assumption: str


@dataclass(frozen=True)
class CausalReview:
    hypothesis: CausalHypothesis
    status: str
    reason: str
    inferred: bool = True
    confidence: None = None


def _ancestors(nodes: set[str], parents: Mapping[str, frozenset[str]]) -> set[str]:
    seen = set(nodes)
    todo = list(nodes)
    while todo:
        extra = parents[todo.pop()] - seen
        seen.update(extra)
        todo.extend(extra)
    return seen


def review_causality(hypothesis: CausalHypothesis, *, scope: ProfileScope, max_nodes: int,
                     visible: Callable[[str], bool], recheck: Callable[[], bool]) -> CausalReview | None:
    """Check a proposed back-door adjustment; accept identification only under stated assumptions."""
    h = hypothesis
    if h.scope != scope or not recheck() or max_nodes < 1 or len(h.parents) > max_nodes:
        return None
    refs = (h.ref, *h.support_refs, *h.counter_refs, h.experiment_ref)
    if not all(ref.strip() and visible(ref) for ref in sorted(refs)):
        return None
    parents = {node: frozenset(values) for node, values in h.parents.items()}
    x, y, z = h.treatment, h.outcome, h.adjustment
    nodes = parents.keys()
    if (not all(node.strip() for node in nodes) or x == y or not ({x, y} | z | h.observed) <= nodes
            or any(not values <= nodes for values in parents.values())):
        raise ValueError("invalid causal graph variables")
    try:
        tuple(TopologicalSorter(parents).static_order())
    except CycleError as exc:
        raise ValueError("causal graph must be acyclic") from exc
    reason = "backdoor_blocked"
    required = {"consistent_intervention", "causal_graph_complete", "measurement_valid", "positivity"}
    if not required <= set(h.assumptions) or not h.counterfactual_assumption.strip():
        reason = "assumptions_unstated"
    elif not ({x, y} | z) <= h.observed or z & {x, y}:
        reason = "unobserved_or_endpoint_adjustment"
    elif any(x in _ancestors({node}, parents) for node in z):
        reason = "post_treatment_adjustment"
    else:
        # D-separation by moralization of the ancestral graph after cutting outgoing treatment arrows.
        backdoor = {node: ps - {x} for node, ps in parents.items()}
        ancestral = _ancestors({x, y} | z, backdoor)
        graph = {node: set() for node in ancestral}
        for child in ancestral:
            ps = backdoor[child]
            for node in ps:
                graph[child].add(node)
                graph[node].update((ps - {node}) | {child})
        reachable = {x}
        todo = [x]
        while todo:
            new = graph[todo.pop()] - z - reachable
            reachable.update(new)
            todo.extend(new)
        if y in reachable:
            reason = "open_backdoor_path"
    status = "conditionally_identified" if reason == "backdoor_blocked" else "not_identified"
    snapshot = CausalHypothesis(h.scope, h.ref, MappingProxyType(parents), x, y, z, h.observed, h.assumptions,
                                h.support_refs, h.counter_refs, h.experiment_ref, h.counterfactual_assumption)
    return CausalReview(snapshot, status, reason) if all(visible(ref) for ref in sorted(refs)) and recheck() else None


@dataclass(frozen=True)
class LoggedDecision:
    scope: ProfileScope
    ref: str
    origin: str
    strategy_version: str
    experiment_ref: str
    acted_at: datetime
    decision_recorded_at: datetime
    maturity_at: datetime
    feedback_at: datetime | None
    feedback_recorded_at: datetime | None
    source_refs: tuple[str, ...]
    observed: bool
    action: str
    behavior: Mapping[str, float]
    reward: float | None
    logged_propensity: float | None
    q_values: Mapping[str, float] | None = None


def evaluate_delayed_policy(decisions: Iterable[LoggedDecision], *, review: CausalReview, scope: ProfileScope,
                            strategy_version: str, as_of: datetime, target: Mapping[str, float],
                            visible: Callable[[str], bool], recheck: Callable[[], bool],
                            scan_limit: int, min_samples: int, min_effective_samples: int,
                            min_propensity: float, expected_mature_origins: frozenset[str],
                            withdrawn_origins: frozenset[str] = frozenset()) -> dict | None:
    """Estimate under the reviewed assumptions on a complete, mature, independent cohort."""
    if review.hypothesis.scope != scope or not recheck():
        return None
    refs = {review.hypothesis.ref, review.hypothesis.experiment_ref,
            *review.hypothesis.support_refs, *review.hypothesis.counter_refs}

    def insufficient(reason):
        if not all(visible(ref) for ref in sorted(refs)) or not recheck():
            return None
        return {"status": "insufficient", "reason": reason, "deploy_allowed": False}
    if (min(scan_limit, min_samples, min_effective_samples) < 1 or not strategy_version.strip()
            or not 0 < min_propensity <= 1):
        raise ValueError("positive cohort bounds and explicit version required")
    current = review_causality(review.hypothesis, scope=scope, max_nodes=256, visible=visible, recheck=recheck)
    if current is None:
        return None
    if review.status != "conditionally_identified" or current.status != "conditionally_identified":
        return insufficient("causal_preconditions")
    if not review.hypothesis.adjustment <= dict(scope.context).keys():
        return insufficient("conditional_target_required")
    h = current.hypothesis
    expected = expected_mature_origins - withdrawn_origins
    if len(expected) > scan_limit:
        return insufficient("scan_limit")
    at = absolute_time(as_of)
    cohort = {}
    by_ref = {}
    policy = dict(target)
    for i, row in enumerate(decisions, 1):
        if i > scan_limit:
            return insufficient("scan_limit")
        if (row.scope != scope or row.strategy_version != strategy_version or row.experiment_ref != h.experiment_ref
                or not row.observed or row.origin in withdrawn_origins):
            continue
        acted, maturity = absolute_time(row.acted_at), absolute_time(row.maturity_at)
        decision_recorded = absolute_time(row.decision_recorded_at)
        if decision_recorded > at:
            continue
        if maturity > at and row.origin not in expected:
            continue
        incoming = {row.ref, *row.source_refs}
        if not row.origin.strip() or not row.source_refs or not all(ref.strip() and visible(ref) for ref in incoming):
            return None
        refs.update(incoming)
        if min(maturity, decision_recorded) < acted:
            return insufficient("invalid_temporal_order")
        if maturity > at:
            return insufficient("cohort_maturity_mismatch")
        feedback = absolute_time(row.feedback_at) if row.feedback_at is not None else None
        feedback_recorded = absolute_time(row.feedback_recorded_at) if row.feedback_recorded_at is not None else None
        if feedback is not None and (feedback < acted or feedback_recorded is not None and feedback_recorded < feedback):
            return insufficient("invalid_temporal_order")
        if feedback is None or feedback_recorded is None or feedback_recorded > at or row.reward is None:
            return insufficient("mature_feedback_missing")
        if (type(row.logged_propensity) not in (int, float) or not isfinite(row.logged_propensity)
                or not min_propensity <= row.logged_propensity <= 1
                or any(0 < p < min_propensity and policy.get(a, 0) > 0 for a, p in row.behavior.items())):
            return insufficient("insufficient_propensity")
        if by_ref.get(row.ref, row.origin) != row.origin:
            return insufficient("conflicting_reference")
        by_ref[row.ref] = row.origin
        datum = dict(available_actions=tuple(sorted(row.behavior)), behavior_policy=dict(row.behavior),
                     target_policy=policy, selected_action=row.action, reward=row.reward,
                     propensity=row.logged_propensity, q_values=dict(row.q_values or {}))
        signature = (acted, maturity, feedback, datum)
        if row.origin in cohort and cohort[row.origin] != signature:
            return insufficient("conflicting_source")
        cohort[row.origin] = signature
    if expected != cohort.keys():
        return insufficient("mature_cohort_incomplete")
    result = evaluate_policy([row[3] for row in cohort.values()], min_samples=min_samples,
                             min_effective_samples=min_effective_samples)
    if not all(visible(ref) for ref in sorted(refs)) or not recheck():
        return None
    return {**result, "source_refs": tuple(sorted(refs)), "hypothesis_ref": h.ref,
            "inferred": True, "confidence": None}


@dataclass(frozen=True)
class SimulatedOutcome:
    hypothetical: float
    reference: float
    hypothesis_ref: str
    experiment_ref: str
    observation_eligible: bool = False


def simulate_counterfactual(review: CausalReview, *, scope: ProfileScope, treatment_values: tuple[float, float],
                            intercepts_and_noise: Mapping[str, float],
                            coefficients: Mapping[str, Mapping[str, float]],
                            visible: Callable[[str], bool], recheck: Callable[[], bool]) -> SimulatedOutcome | None:
    """Paired do-interventions in a supplied linear SCM with the same exogenous realization."""
    h = review.hypothesis
    refs = (h.ref, h.experiment_ref, *h.support_refs, *h.counter_refs)
    if (h.scope != scope or not recheck() or not h.counterfactual_assumption.strip()
            or not all(visible(ref) for ref in refs)):
        return None
    parents = h.parents
    if (set(intercepts_and_noise) != parents.keys() or set(coefficients) != parents.keys()
            or any(set(coefficients[node]) != parents[node] for node in parents)
            or not all(isfinite(value) for value in (*intercepts_and_noise.values(), *treatment_values))
            or not all(isfinite(value) for row in coefficients.values() for value in row.values())):
        raise ValueError("linear SCM must exactly match the reviewed graph")
    outcomes = []
    order = tuple(TopologicalSorter(parents).static_order())
    for treatment in treatment_values:
        values = {}
        for node in order:
            values[node] = treatment if node == h.treatment else intercepts_and_noise[node] + sum(
                coefficients[node][parent] * values[parent] for parent in sorted(parents[node])
            )
            if not isfinite(values[node]):
                raise ValueError("nonfinite structural outcome")
        outcomes.append(values[h.outcome])
    hypothetical, reference = outcomes
    result = SimulatedOutcome(hypothetical, reference, h.ref, h.experiment_ref)
    return result if all(visible(ref) for ref in refs) and recheck() else None
