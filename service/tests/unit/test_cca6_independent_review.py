from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from threading import Event

import pytest

from test_cca6_isolated import (
    AT, EARLIER, SCOPE, decision, dispatch, estimate, explore, history, hypothesis,
    opportunity, review, sandbox,
)


def test_latent_backdoor_and_forged_identification_never_unlock_off_policy_estimate():
    h = hypothesis({"U": (), "X": ("U",), "Y": ("X", "U")})
    h = replace(h, observed=frozenset({"X", "Y"}))
    result = review(h)
    assert result.status == "not_identified" and result.reason == "open_backdoor_path"
    assert review(replace(h, adjustment=frozenset({"U"}))).reason == "unobserved_or_endpoint_adjustment"
    forged = replace(result, status="conditionally_identified", reason="backdoor_blocked")
    response = estimate([decision("d1", "a"), decision("d2", "b")], review=forged)
    assert response["reason"] == "causal_preconditions" and "ips" not in response


def test_delayed_feedback_respects_record_time_and_complete_expected_cohort():
    first, second = decision("d1", "a"), decision("d2", "b")
    expected = frozenset({"d1", "d2", "d3"})
    assert estimate([first, second], expected_mature_origins=expected)["reason"] == "mature_cohort_incomplete"
    late = AT + timedelta(hours=2)
    second = replace(second, feedback_at=EARLIER, feedback_recorded_at=late)
    assert estimate([first, second])["reason"] == "mature_feedback_missing"
    assert estimate([first, second], as_of=late)["status"] == "evaluated"
    unseen = replace(second, decision_recorded_at=late)
    assert estimate([first, unseen], expected_mature_origins=expected)["reason"] == "mature_cohort_incomplete"
    assert estimate([first, replace(second, maturity_at=late)],
                    expected_mature_origins=frozenset({"d1", "d2"}))["reason"] == "cohort_maturity_mismatch"


@pytest.mark.parametrize("path", ["causal", "ope", "explore", "reminder"])
def test_concurrent_revocation_during_review_before_disclosure_or_commit(path):
    entered, released, revoked = Event(), Event(), Event()

    def checkpoint():
        entered.set()
        assert released.wait(4), "revocation barrier timed out"
        return True

    def fresh():
        return not revoked.is_set()

    box = sandbox()
    h = hypothesis()
    first, second = decision("d1", "a"), decision("d2", "b")
    gate = {
        "causal": lambda: review(h, visible=lambda ref: checkpoint() if ref == "obs:c" else True, recheck=fresh),
        "ope": lambda: estimate([first, second],
                               visible=lambda ref: checkpoint() if ref == "evidence:d2" else True, recheck=fresh),
        "explore": lambda: explore((opportunity(),), may_explore=lambda *_: checkpoint(), recheck=fresh),
        "reminder": lambda: dispatch(box, dependencies_ready=lambda _: checkpoint(), recheck=fresh),
    }
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(gate[path])
        try:
            assert entered.wait(4), "projection did not reach checkpoint"
            revoked.set()
        finally:
            released.set()
        assert pending.result(timeout=4) is None
    assert history(box) == ()


def test_hidden_mature_decision_cannot_leak_timing_diagnostics():
    a, b = decision("d1", "a"), decision("d2", "b")
    malformed = replace(b, acted_at=AT+timedelta(hours=1))
    assert estimate([a, malformed])["reason"] == "invalid_temporal_order"
    assert estimate([a, malformed], visible=lambda ref: ref != "evidence:d2") is None
