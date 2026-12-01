"""Finite reference model, deliberately independent of the live implementation."""
from dataclasses import dataclass, replace
from itertools import product


@dataclass(frozen=True)
class State:
    revision: int = 0
    grant: bool = True
    permit: int | None = None
    issued: bool = False
    committed: bool = False
    unknown: bool = False
    cache_revision: int | None = None


def step(state, action, *, valid_support, simulation):
    if action == "issue" and state.grant and not state.issued:
        return replace(state, permit=state.revision, issued=True), "issued"
    if action == "revoke" and state.grant:
        return replace(state, grant=False, revision=state.revision + 1), "revoked"
    if action == "cache" and state.grant:
        return replace(state, cache_revision=state.revision), "cached"
    if action == "disclose" and state.grant and state.cache_revision == state.revision:
        return state, "disclosed"
    if action in {"commit", "lost_ack", "failed_commit"} and state.grant and state.permit == state.revision:
        consumed = replace(state, permit=None)
        if valid_support and not simulation and action != "failed_commit":
            return replace(consumed, committed=True, unknown=action == "lost_ack"), "committed"
        return consumed, "rejected"
    if action == "reconcile" and state.unknown:
        return replace(state, unknown=False), "reconciled"
    return state, "denied"


def test_all_interleavings_through_depth_six():
    actions = ("issue", "revoke", "cache", "disclose", "commit", "lost_ack", "failed_commit", "reconcile")
    checked = 0
    witnessed = set()
    for valid, simulation in product((False, True), repeat=2):
        frontier = {State()}
        for _ in range(6):
            following = set()
            for state, action in product(frontier, actions):
                updated, event = step(state, action, valid_support=valid, simulation=simulation)
                witnessed.add(event)
                if event == "committed":
                    assert state.grant and state.permit == state.revision
                    assert valid and not simulation and not state.committed
                    assert updated.committed and updated.permit is None
                if event == "disclosed":
                    assert state.grant and state.cache_revision == state.revision
                if event == "reconciled":
                    assert state.committed == updated.committed and not updated.unknown
                if event == "rejected":
                    assert updated.committed == state.committed
                following.add(updated)
                checked += 1
            frontier = following
    assert checked == 1728
    assert {"issued", "revoked", "cached", "disclosed", "committed", "reconciled", "rejected", "denied"} == witnessed
