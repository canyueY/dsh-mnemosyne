"""Explicit, read-only dual-track CCA comparison over one scoped snapshot."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from time import monotonic
from typing import Callable, Iterable, Mapping

from cognitive_memory.cognition.contextual_preferences import PreferenceRecord, project_preference
from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time
from cognitive_memory.metacognition.adaptive_control import Decision, Option, choose_action
from cognitive_memory.metacognition.diagnostics import Action, Signals
from cognitive_memory.retrieval.cca_hybrid import Candidate, rank_authorized


@dataclass(frozen=True)
class ShadowSnapshot:
    scope: ProfileScope
    grant_revision: str
    data_revision: str
    candidates: tuple[Candidate, ...]
    preferences: tuple[PreferenceRecord, ...] = ()


@dataclass(frozen=True)
class ShadowLane:
    retrieved: tuple[str, ...]
    decision: Action
    preference_status: str


@dataclass(frozen=True)
class ShadowResult:
    baseline: ShadowLane
    candidate: ShadowLane | None
    candidate_state: str


Channel = Callable[[tuple[Candidate, ...]], Iterable[str]]


def compare_shadow(snapshot: ShadowSnapshot, *, scope: ProfileScope, at: datetime,
                   baseline_channels: Mapping[str, Channel], candidate_channels: Mapping[str, Channel],
                   current_revisions: Callable[[], tuple[str, str] | None],
                   authorized: Callable[[Candidate], bool], preference_visible: Callable[[PreferenceRecord], bool],
                   limit: int, scan_budget: int, shadow_timeout_s: float,
                   probe_budget: int = 0, advisory_channels: frozenset[str] = frozenset(), enabled: bool = False,
                   clock: Callable[[], float] = monotonic) -> ShadowResult | None:
    """Run only with explicit opt-in. The input contains no mutation or execution callback."""
    if not enabled:
        return None
    if (min(limit, scan_budget) < 1 or limit > scan_budget or not isfinite(shadow_timeout_s)
            or shadow_timeout_s <= 0 or type(probe_budget) is not int or probe_budget < 0
            or not snapshot.grant_revision or not snapshot.data_revision):
        raise ValueError("invalid isolated shadow budget or revision")
    if scope != snapshot.scope:
        return None
    at = absolute_time(at)
    revision = (snapshot.grant_revision, snapshot.data_revision)

    def fresh():
        return current_revisions() == revision

    if not fresh() or max(len(snapshot.candidates), len(snapshot.preferences)) > scan_budget:
        return None
    by_id = {row.ref: row for row in snapshot.candidates}
    if len(by_id) != len(snapshot.candidates):
        return None

    def permits(row: Candidate):
        return row.bank == scope.bank and authorized(row)

    def rank(channels, recheck, advisory=frozenset()):
        return rank_authorized(snapshot.candidates, channels, authorize=permits, recheck=recheck, at=at,
                               limit=limit, k=60, candidate_budget=scan_budget, per_channel_budget=scan_budget,
                               advisory_channels=advisory)

    def lane(ranked, preference_status):
        refs = tuple(ref for ref, _ in ranked)
        if not all(permits(by_id[ref]) for ref in refs):
            return None
        # A recall hit only qualifies for verification. Unknown risk never produces an answer.
        options = (Option(Action.VERIFY if refs else Action.RETRIEVE, 1, .5),)
        decision: Decision = choose_action(Signals(True, True, bool(refs)), options, budget=probe_budget, cost_per_unit=0,
                                           estimated_answer_risk=None, max_answer_risk=0,
                                           authorized=lambda action: action in {Action.VERIFY, Action.RETRIEVE}, recheck=fresh)
        if not fresh():
            return None
        return ShadowLane(refs, decision.action, preference_status)

    primary = rank(baseline_channels, fresh)
    if primary is None:
        return None
    baseline = lane(primary, "disabled")
    if baseline is None:
        return None

    deadline = clock() + shadow_timeout_s
    def usable():
        return clock() < deadline and fresh()

    candidate = None
    state = "unavailable"
    preference_inputs = set()

    def visible_for_candidate(row):
        allowed = preference_visible(row)
        if allowed:
            preference_inputs.add(row)
        return allowed

    try:
        ranked = rank(candidate_channels, usable, advisory_channels)
        if ranked is not None and usable():
            # The scoped view may abstain. Only its categorical status is exposed.
            view = project_preference(snapshot.preferences, scope=scope, topic="detail", as_of=at, enabled=True,
                                      min_roots=2, scan_limit=scan_budget, visible=visible_for_candidate, recheck=usable)
            if view is not None and usable():
                candidate = lane(ranked, view.status)
                state = "compared" if candidate else "unavailable"
    except Exception:
        state = "candidate_failed"
    if not fresh() or not all(permits(by_id[ref]) for ref in baseline.retrieved):
        return None
    if candidate is not None:
        try:
            if (not all(permits(by_id[ref]) for ref in candidate.retrieved)
                    or not all(preference_visible(row) for row in preference_inputs)):
                candidate, state = None, "unavailable"
        except Exception:
            candidate, state = None, "candidate_failed"
    if clock() >= deadline:
        candidate, state = None, "timeout"
    if not fresh():
        return None
    return ShadowResult(baseline, candidate, state)
