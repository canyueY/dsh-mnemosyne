from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event

import pytest

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.retrieval.authorized_graph import personalized_pagerank
from cognitive_memory.retrieval.cca_hybrid import Candidate, rank_authorized
from test_consolidation_round import service

AT = datetime(2026, 11, 28, tzinfo=timezone.utc)
WINDOW = TimeInterval(AT, open_end=True)


def rank(rows, channels, **kwargs):
    args = dict(authorize=lambda row: row.bank == "personal", recheck=lambda: True,
                at=AT, k=60, limit=3, candidate_budget=8, per_channel_budget=8)
    return rank_authorized(rows, channels, **(args | kwargs))


def test_rrf_seed_prior_can_break_two_channel_tie_and_advisory_preserves_base():
    rows = [Candidate(ref, "personal", ref, WINDOW) for ref in ["exact", "near", "extra"]]
    base = {"lexical": lambda _: ["near", "exact"], "dense": lambda _: ["exact", "near"]}
    combined = base | {"graph": lambda _: ["near", "exact", "extra"]}
    assert rank(rows, base)[0][0] == "exact"
    assert rank(rows, combined)[0][0] == "near"
    preserved = rank(rows, combined, advisory_channels=frozenset({"graph"}))
    assert preserved[:2] == rank(rows, base)
    assert preserved[-1][0] == "extra"


def test_hidden_and_expired_nodes_are_absent_from_graph_snapshot():
    authorized = [Candidate(x, "personal", x, WINDOW) for x in ["a", "b"]]
    hidden = Candidate("hidden", "private", "private", WINDOW)
    expired = Candidate("old", "personal", "old", TimeInterval(AT-timedelta(days=1), AT))
    def graph(snapshot):
        got = personalized_pagerank(
            [row.ref for row in snapshot], [("a", "b"), ("a", "hidden"), ("a", "old")],
            {"a": 1, "hidden": 100, "old": 100}, authorized=lambda _: True, recheck=lambda: True,
            alpha=.15, tolerance=1e-9, max_iterations=160, max_nodes=4, max_edges=4,
        )
        return [ref for ref, score in got.scores if score > 0]
    assert rank(authorized, {"graph": graph}) == rank(authorized + [hidden, expired], {"graph": graph})


@pytest.mark.parametrize("stage", ["during_graph", "before_first_channel"])
def test_real_revoke_stops_disclosure_and_later_channel(service, stage):
    db = service.db
    register_agent(db, agent_id="review")
    token = issue_grant(db, "review", permissions=["memory.read"], banks=["personal"])["agent_token"]
    grant = authenticate_agent(db, "review", token)
    entered, resume = Event(), Event()
    called = []
    def wait():
        entered.set()
        assert resume.wait(10)
    def authorize(row):
        if stage == "before_first_channel":
            wait()
        return True
    def fresh():
        try:
            current = authenticate_agent(db, "review", token)
        except AgentAccessError:
            return False
        return (current.id, current.revision) == (grant.id, grant.revision)
    def graph(snapshot):
        called.append("graph")
        wait()
        return ["a"]
    def later(snapshot):
        called.append("later")
        return ["a"]
    with ThreadPoolExecutor(max_workers=1) as worker:
        out = worker.submit(rank, [Candidate("a", "personal", "a", WINDOW)], {"graph": graph, "later": later},
                            authorize=authorize, recheck=fresh)
        try:
            assert entered.wait(10)
            revoke_grant(db, "review")
        finally:
            resume.set()
        assert out.result(timeout=10) is None
    assert called == (["graph"] if stage == "during_graph" else [])
