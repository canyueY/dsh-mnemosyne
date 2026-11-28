from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Event

import pytest

from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.metacognition.adaptive_control import Option, choose_action
from cognitive_memory.metacognition.diagnostics import Action, Issue, Signals
from test_consolidation_round import service

CLEAR = Signals(True, True, True)


def decision(signals, options=(), **kwargs):
    arguments = dict(budget=2, cost_per_unit=.1, estimated_answer_risk=.05, max_answer_risk=.1,
                     authorized=lambda _: True, recheck=lambda: True)
    return choose_action(signals, options, **(arguments | kwargs))


def test_compound_diagnosis_cannot_answer_after_only_one_issue_resolves():
    signals = replace(CLEAR, expired=True, opposing_evidence=True, ambiguous=True)
    first = decision(signals, [Option(Action.RETRIEVE, 2, 1), Option(Action.CLARIFY, 2, 2)])
    assert first.action == Action.RETRIEVE and first.issues == (Issue.TEMPORAL, Issue.AMBIGUITY, Issue.CONFLICT)
    after = decision(replace(signals, expired=False), budget=0)
    assert after.action == Action.PAUSE and after.issues == (Issue.AMBIGUITY, Issue.CONFLICT)


def test_unknown_is_not_missing_and_neither_allows_unverified_answer():
    assert decision(replace(CLEAR, evidence_available=None)).issues == (Issue.UNKNOWN,)
    assert decision(replace(CLEAR, evidence_available=False)).issues == (Issue.MISSING,)
    assert decision(CLEAR, estimated_answer_risk=None).action == Action.PAUSE


@pytest.mark.parametrize("action", [Action.VERIFY, Action.ANSWER])
def test_revoke_during_action_authorization_suppresses_proposal(service, action):
    db = service.db
    register_agent(db, agent_id="cca4-review")
    token = issue_grant(db, "cca4-review", permissions=["memory.read"], banks=["personal"])["agent_token"]
    received, resume = Event(), Event()
    starting = authenticate_agent(db, "cca4-review", token)
    def authorize(_):
        authenticate_agent(db, "cca4-review", token)
        received.set()
        assert resume.wait(10)
        return True
    def fresh():
        try:
            current = authenticate_agent(db, "cca4-review", token)
        except AgentAccessError:
            return False
        return (current.id, current.revision) == (starting.id, starting.revision)
    options = [Option(Action.VERIFY, 2, 1)] if action==Action.VERIFY else []
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(decision, CLEAR, options, authorized=authorize, recheck=fresh)
        try:
            assert received.wait(10)
            revoke_grant(db, "cca4-review")
        finally:
            resume.set()
        assert pending.result(timeout=10).action == Action.REFUSE
