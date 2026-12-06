"""Read-only decisions over explicit hard constraints, resources and objective vectors."""
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import fsum, isfinite
from typing import Callable, Literal, Mapping

from cognitive_memory.cognition.profile_scope import ProfileScope


@dataclass(frozen=True)
class Option:
    id: str
    cost: int
    objectives: tuple[float, ...]
    requires: frozenset[str] = frozenset()
    adds: frozenset[str] = frozenset()
    removes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ProblemSpec:
    scope: ProfileScope
    goal: str
    owner: str
    current_state: frozenset[str]
    success_criteria: frozenset[str]
    obstacles: frozenset[str]
    hard_constraints: frozenset[str]
    authority: frozenset[str]
    budget: int

    def __post_init__(self):
        if (self.owner != self.scope.subject or not self.goal.strip() or not self.success_criteria
                or type(self.budget) is not int or self.budget < 0
                or not self.hard_constraints <= self.current_state or self.obstacles & self.current_state):
            raise ValueError("explicit original goal, success conditions, owner and budget required")


def _feasible(problem: ProblemSpec, option: Option, state: frozenset[str], budget: int,
              permit: Callable[[str], bool]) -> bool:
    return (option.id in problem.authority and option.cost <= budget and option.requires <= state
            and not option.removes & problem.hard_constraints
            and not option.adds & problem.obstacles and permit(option.id))


def _validate(options: tuple[Option, ...]):
    dims = {len(x.objectives) for x in options}
    if (len({x.id for x in options}) != len(options) or len(dims) > 1
            or any(not x.id.strip() or type(x.cost) is not int or x.cost < 0 or x.adds & x.removes
                   or not x.objectives or not all(isfinite(value) for value in x.objectives) for x in options)):
        raise ValueError("invalid decision alternatives")


def pareto(problem: ProblemSpec, options: tuple[Option, ...], *, permit: Callable[[str], bool],
           recheck: Callable[[], bool]) -> tuple[Option, ...] | None:
    """Keep feasible non-dominated choices, with objectives already oriented higher-is-better."""
    if not recheck():
        return None
    _validate(options)
    feasible = tuple(x for x in options if _feasible(problem, x, problem.current_state, problem.budget, permit))
    frontier = tuple(x for x in feasible if not any(
        y.objectives != x.objectives and all(a >= b for a, b in zip(y.objectives, x.objectives))
        for y in feasible
    ))
    return frontier if all(permit(x.id) for x in feasible) and recheck() else None


@dataclass(frozen=True)
class PlanCandidate:
    goal: str
    success_criteria: frozenset[str]
    actions: tuple[str, ...]
    cost: int
    expanded: int
    status: Literal["candidate", "no_feasible_plan", "budget_exhausted"]


def search_plan(problem: ProblemSpec, options: tuple[Option, ...], *, max_expansions: int,
                permit: Callable[[str], bool], recheck: Callable[[], bool]) -> PlanCandidate | None:
    """Deterministic uniform-cost search (A* with zero heuristic) over modeled state only."""
    if max_expansions < 1:
        raise ValueError("positive expansion bound required")
    if not recheck():
        return None
    _validate(options)
    ids = count()
    ordered = sorted(options, key=lambda x: x.id)
    initial = problem.current_state
    queue = [(0, next(ids), initial, ())]
    cheapest = {initial: 0}
    expanded = 0
    relevant = set()
    def result(status, path=(), cost=0):
        if not all(permit(action) for action in sorted(relevant)) or not recheck():
            return None
        return PlanCandidate(problem.goal, problem.success_criteria, path, cost, expanded, status)
    while queue:
        cost, _, state, path = heappop(queue)
        if cheapest[state] != cost:
            continue
        if problem.success_criteria <= state:
            return result("candidate", path, cost)
        if expanded == max_expansions:
            return result("budget_exhausted")
        expanded += 1
        for option in ordered:
            if not _feasible(problem, option, state, problem.budget - cost, permit):
                continue
            relevant.add(option.id)
            successor = (state - option.removes) | option.adds
            score = cost + option.cost
            if score < cheapest.get(successor, problem.budget + 1):
                cheapest[successor] = score
                heappush(queue, (score, next(ids), successor, (*path, option.id)))
    return result("no_feasible_plan")


@dataclass(frozen=True)
class Opportunity:
    id: str
    channel: Literal["novelty", "uncertainty"]
    boundary: Literal["thought", "experiment", "external"]
    cost: int
    utility_cost: float
    risk: float
    novelty: float
    goal_relevance: float
    # Each posterior is supplied for one possible signal and already marginalized over latent states.
    posteriors: tuple[Mapping[str, float], ...]
    signal_probabilities: tuple[float, ...] | None = None


@dataclass(frozen=True)
class ExplorationCandidate:
    id: str
    channel: str
    boundary: str
    evsi_interval: tuple[float, float]
    novelty: float
    goal_relevance: float
    cost: int
    risk: float


def exploration_candidates(problem: ProblemSpec, prior: Mapping[str, float], options: tuple[Option, ...],
                           opportunities: tuple[Opportunity, ...], *, max_risk: float, max_candidates: int,
                           seen: frozenset[str], permit: Callable[[str], bool],
                           may_explore: Callable[[str, str], bool], recheck: Callable[[], bool]
                           ) -> tuple[ExplorationCandidate, ...] | None:
    """Evaluate queries over the same feasible decisions using calibrated probabilities or scenarios."""
    if max_candidates < 1 or not isfinite(max_risk) or max_risk < 0:
        raise ValueError("explicit exploration bounds required")
    if not recheck():
        return None
    if len(opportunities) > max_candidates:
        return None
    _validate(options)
    feasible = {x.id for x in options if _feasible(problem, x, problem.current_state, problem.budget, permit)}
    if not feasible:
        return () if recheck() else None
    def value(utilities, eligible):
        if not eligible <= utilities.keys() or not all(isfinite(utilities[a]) for a in eligible):
            raise ValueError("scenario utilities incomplete")
        return max(utilities[a] for a in eligible)
    before = value(prior, feasible)
    output = []
    ids = set()
    for q in opportunities:
        if (not q.id.strip() or q.id in ids or q.channel not in {"novelty", "uncertainty"}
                or q.boundary not in {"thought", "experiment", "external"}
                or type(q.cost) is not int or q.cost < 0
                or any(not isfinite(v) or v < 0 for v in (q.utility_cost, q.risk, q.novelty, q.goal_relevance))):
            raise ValueError("invalid exploration opportunity")
        ids.add(q.id)
        if (q.id in seen or q.cost > problem.budget or q.risk > max_risk or not q.goal_relevance
                or q.id not in problem.authority or not may_explore(q.id, q.boundary)):
            continue
        after = {x.id for x in options if x.id in feasible and x.cost + q.cost <= problem.budget}
        if not after or not q.posteriors:
            continue
        changes = tuple(value(row, after) - before - q.utility_cost for row in q.posteriors)
        if not all(isfinite(change) for change in changes):
            raise ValueError("nonfinite information value")
        if q.signal_probabilities is None:
            low, high = min(changes), max(changes)
        else:
            p = q.signal_probabilities
            if (len(p) != len(changes) or any(not isfinite(w) or not 0 <= w <= 1 for w in p)
                    or abs(fsum(p) - 1) > 1e-9
                    or any(abs(fsum(w * row[a] for w, row in zip(p, q.posteriors)) - prior[a]) > 1e-8
                           for a in after)):
                raise ValueError("signal distribution inconsistent with prior")
            # Unreachable signal branches must not influence expected value.
            low = high = fsum(w * gain for w, gain in zip(p, changes))
        if low > 0 or (q.channel == "novelty" and q.novelty > 0 and high > 0):
            output.append(ExplorationCandidate(q.id, q.channel, q.boundary, (low, high),
                                               q.novelty, q.goal_relevance, q.cost, q.risk))
    if (not all(permit(x) for x in sorted(feasible)) or
            not all(may_explore(q.id, q.boundary) for q in output) or not recheck()):
        return None
    return tuple(output)


@dataclass(frozen=True)
class TransferRule:
    version: str
    source: ProfileScope
    evidence_refs: tuple[str, ...]
    required_structure: frozenset[str]
    causal_preconditions: frozenset[str]
    known_failures: frozenset[str]


def assess_transfer(rule: TransferRule, target: ProfileScope, *,
                    structure: frozenset[str], causal_preconditions: frozenset[str],
                    active_failures: frozenset[str], source_visible: Callable[[str], bool],
                    may_transfer: Callable[[ProfileScope, ProfileScope], bool],
                    recheck: Callable[[], bool]) -> str | None:
    if not recheck() or not may_transfer(rule.source, target):
        return None
    if not rule.version.strip() or not rule.evidence_refs or not rule.causal_preconditions:
        return "insufficient" if recheck() else None
    if not all(ref.strip() and source_visible(ref) for ref in rule.evidence_refs):
        return None
    compatible = (rule.required_structure <= structure and rule.causal_preconditions <= causal_preconditions
                  and not rule.known_failures & active_failures)
    result = "candidate" if compatible else "negative_transfer_risk"
    if not all(source_visible(ref) for ref in rule.evidence_refs) or not may_transfer(rule.source, target) or not recheck():
        return None
    return result


@dataclass(frozen=True)
class ReframeProposal:
    original: ProblemSpec
    proposed_obstacles: frozenset[str]
    rationale: str
    requires_owner_decision: bool = True


def propose_reframe(problem: ProblemSpec, *, obstacles: frozenset[str], rationale: str,
                    authorized: Callable[[ProfileScope], bool], recheck: Callable[[], bool]) -> ReframeProposal | None:
    if not recheck() or not authorized(problem.scope) or not rationale.strip():
        return None
    proposal = ReframeProposal(problem, obstacles, rationale)
    return proposal if authorized(problem.scope) and recheck() else None


def preview_exploration_step(problem, prior, options, opportunities, *, spent, max_risk,
                             seen, permit, may_explore, recheck):
    """Recommend at most one positive-lower-bound query within the remaining budget."""
    from dataclasses import replace

    if not 0 <= spent <= problem.budget or len(opportunities) > 32 or len(options) > 32:
        raise ValueError("invalid_exploration_budget")
    remaining = problem.budget - spent
    if not remaining:
        return {"status": "budget_exhausted", "spent": spent, "candidate": None}
    candidates = exploration_candidates(
        replace(problem, budget=remaining), prior, options, opportunities, max_risk=max_risk,
        max_candidates=32, seen=seen, permit=permit, may_explore=may_explore, recheck=recheck,
    )
    if candidates is None:
        return {"status": "scope_unavailable", "spent": spent, "candidate": None}
    positive = [q for q in candidates if q.evsi_interval[0] > 0]
    chosen = min(positive, key=lambda q: (-q.evsi_interval[0], q.cost, q.id), default=None)
    return {"status": "candidate" if chosen else "nonpositive_evsi",
            "spent": spent, "remaining": remaining, "candidate": chosen}
