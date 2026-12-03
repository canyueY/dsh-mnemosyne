import tempfile
from datetime import datetime, timedelta, timezone

import pytest

from cognitive_memory.bootstrap import build_context
from cognitive_memory.metacognition.store import MetacogError, MetacogStore
from cognitive_memory.state.profile import (
    active_state,
    apply_bias,
    exposure,
    plan_motivation,
    profile_hypothesis,
    record_state,
    revise_self_model,
)


def test_state_sources_stay_separate_and_expire():
    start = datetime(2026, 11, 28, tzinfo=timezone.utc)
    rows = [
        record_state({"source": source, "subject": source, "expires_at": start + timedelta(minutes=5)}, now=start)
        for source in ("user_explicit", "runtime_observed", "persona_simulated", "inferred")
    ]
    assert [row["source"] for row in rows] == [
        "user_explicit",
        "runtime_observed",
        "persona_simulated",
        "inferred",
    ]
    assert all(row["writes_facts"] is False for row in rows)
    with pytest.raises(ValueError):
        record_state({"source": "clinical"})
    expired = active_state(rows[0], now=start + timedelta(minutes=5))
    assert expired["active"] is False


def test_bias_changes_weights_only():
    baseline = {"filter_weight": 1, "threat_weight": 1, "facts": ["pan"], "permissions": ["memory.read"]}
    state = record_state({
        "source": "runtime_observed",
        "effects": {"filter_weight": 0.2, "threat_weight": 2},
    })
    state["effects"] = {"filter_weight": 0.2, "threat_weight": 2}
    result = apply_bias(baseline, state)
    assert result["changed"] == ["filter_weight", "threat_weight"]
    assert result["effective"]["facts"] == ["pan"]
    assert result["effective"]["permissions"] == ["memory.read"]
    assert result["neutral"]["filter_weight"] == 1
    assert result["neutral"]["threat_weight"] == 1


def test_big5_stays_null_for_one_sentence_or_a_repeated_source():
    one = profile_hypothesis({
        "sentences": [{"source": "chat-1", "text": "我很外向"}],
        "axes": {"extraversion": 0.9},
        "method": "self-report",
        "negation": None,
        "expires_at": "2026-12-01T00:00:00+00:00",
    })
    assert one["stable"] is False
    assert one["clinical"] is False
    assert all(value is None for value in one["axes"].values())
    assert one["method"] == "self-report"
    assert one["expires_at"] == "2026-12-01T00:00:00+00:00"
    repeated = profile_hypothesis({
        "sentences": [
            {"source": "chat-1", "text": "我很外向"},
            {"source": "chat-1", "text": "我很外向"},
        ],
        "axes": {"extraversion": 0.9},
    })
    assert repeated["stable"] is False
    denied = profile_hypothesis({
        "sentences": [
            {"source": "chat-1", "text": "我很外向"},
            {"source": "chat-2", "text": "不是"},
        ],
        "negation": "外向",
        "axes": {"extraversion": 0.9},
    })
    assert denied["negation"] == "外向"
    assert denied["stable"] is False


def test_motivation_cannot_widen_a_grant():
    missing = plan_motivation({})
    assert missing["detail"] == "missing_goal_source"
    assert missing["grant_widened"] is False
    refused = plan_motivation({"goal_source": "user", "widen_grant": True})
    assert refused["detail"] == "grant_widening_refused"


def test_exposure_changes_familiarity_not_preference_or_fact():
    updated = exposure({"familiarity": 1, "fact_status": "unverified", "strategy": "ask"}, repeats=3)
    assert updated["familiarity"] == 4
    assert updated["preference"] is None
    assert updated["fact_status"] == "unverified"
    assert updated["promoted"] is False
    assert updated["strategy"] == "ask"


def test_self_model_requires_an_evaluation_and_a_failure_revises_the_candidate():
    refused = revise_self_model(None, {"self_statement": "我很可靠"})
    assert refused["detail"] == "evaluation_required"
    revised = revise_self_model(
        {"known_failure_modes": []},
        {"evaluation_ids": ["eval-1"], "sample_size": 4, "failure": "missed-counterevidence", "supported_task_types": ["retrieve"]},
    )
    assert revised["ok"] is True
    assert revised["verified"] is False
    assert revised["status"] == "Candidate"
    assert revised["known_failure_modes"] == ["missed-counterevidence"]
    assert revised["evaluation_ids"] == ["eval-1"]


def test_store_rejects_a_self_model_without_an_evaluation():
    ctx = build_context(data_dir=tempfile.mkdtemp(prefix="w06-"), token="w06-temp")
    try:
        store = MetacogStore(ctx.db)
        with pytest.raises(MetacogError):
            store.create_self_model_candidate({"self_statement": "我很可靠"}, actor="test")
        created = store.create_self_model_candidate(
            {"evaluation_ids": ["eval-1"], "sample_size": 2, "supported_task_types": ["retrieve"]},
            actor="test",
        )
    finally:
        ctx.db.close()
    assert created["candidate"]["status"] == "Candidate"
    assert created["candidate"]["evaluation_ids"] == ["eval-1"]
