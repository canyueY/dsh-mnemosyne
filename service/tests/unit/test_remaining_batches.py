from pathlib import Path

from cognitive_memory.demonstration.social import (
    align_modalities,
    choose_exemplar,
    prepare_reproduction,
    social_feedback,
)
from cognitive_memory.grounding.value import embedding_record, invariance_eval, physical_anchor, value_dilemma
from cognitive_memory.learning.credit import (
    associate_replay,
    attribute,
    reinforcement_schedule,
    schema_change,
    strategy_update,
    transfer,
)
from cognitive_memory.prediction import persist_prediction, register_prediction


def test_prediction_is_persisted_before_it_can_be_changed(tmp_path: Path):
    prediction = register_prediction(
        {"target": "pan", "expected": "on-stove", "probability": 0.7, "metric": "brier", "calibration_version": "cal-1"}
    )
    path = tmp_path / "prediction.json"
    first = persist_prediction(path, prediction)
    assert first["ok"] is True
    assert path.exists()
    changed = dict(prediction)
    changed["probability"] = 0.1
    second = persist_prediction(path, changed)
    assert second["ok"] is False
    assert second["detail"] == "prediction_sealed"
    assert second["prediction"]["probability"] == 0.7


def test_credit_keeps_causes_separate_and_does_not_verify():
    result = attribute({"execution": "工具失败", "fact": "内容不对", "expression": "说法太长"})
    assert [item["kind"] for item in result["candidates"]] == ["execution", "fact", "expression"]
    assert result["mixed"] is False
    assert result["claim_confidence"] is None


def test_association_replays_from_the_seed_and_is_not_causal():
    events = [{"id": "pair"}, {"id": "unpaired"}, {"id": "extinction"}]
    assert associate_replay(events, seed=7) == associate_replay(events, seed=7)
    assert associate_replay(events, seed=7) != associate_replay(events, seed=8)


def test_reinforcement_schedule_is_seeded_and_not_applied_to_a_user():
    first = reinforcement_schedule("variable", steps=6, seed=3)
    assert first["rewards"] == reinforcement_schedule("variable", steps=6, seed=3)["rewards"]
    assert first["applied_to_user"] is False
    assert reinforcement_schedule("fixed", steps=6, seed=1)["rewards"] == [0, 0, 1, 0, 0, 1]


def test_strategy_signal_does_not_raise_claim_confidence():
    updated = strategy_update({"source": "self_eval", "strategy": "ask-shorter"})
    assert updated["claim_confidence_delta"] == 0
    assert updated["gate_bypassed"] is False
    assert updated["verified"] is False


def test_transfer_keeps_sources_and_counterevidence():
    result = transfer(
        {"source_refs": ["obs-1"], "counterevidence": ["ev-9"]},
        {"gain": 0.2},
    )
    assert result["source_refs"] == ["obs-1"]
    assert result["counterevidence"] == ["ev-9"]
    assert result["sources_replaced"] is False


def test_schema_change_has_shadow_and_rollback():
    chain = schema_change({"id": "anomaly-1", "accept": True, "previous": "old-schema"})
    assert chain["proposal"]["verified"] is False
    assert chain["evaluation"]["independent"] is True
    assert chain["shadow"]["writes_facts"] is False
    assert chain["rollback"]["restored"] == "old-schema"


def test_exemplar_needs_a_reason_and_authority_is_not_evidence():
    assert choose_exemplar({"authority": 1})["detail"] == "selection_reason_required"
    chosen = choose_exemplar({"reason": "same task", "evidence_ids": ["ev-1"]})
    assert chosen["authority_is_evidence"] is False
    assert chosen["charm_is_evidence"] is False


def test_real_media_and_real_tool_receipts_are_required():
    assert align_modalities({})["status"] == "blocked"
    stopped = prepare_reproduction({"skill": None, "authorized": False})
    assert stopped["executed"] is False
    selected = prepare_reproduction({"skill": "pour", "authorized": True})
    assert selected["detail"] == "real_tool_receipt_required"
    assert selected["executed"] is False


def test_social_feedback_keeps_self_evaluation_from_proving_success():
    assert social_feedback("other", claim="完成了")["independent"] is True
    assert social_feedback("own", claim="我做完了")["kind"] == "own"
    self_eval = social_feedback("self_eval", claim="我成功了")
    assert self_eval["proves_success"] is False
    assert self_eval["independent"] is False


def test_missing_model_and_screen_points_do_not_become_physical_facts():
    missing = embedding_record({"hash": "abc"})
    assert missing["status"] == "blocked"
    assert missing["hash_is_baseline"] is True
    screen = physical_anchor({"space": "screen", "x": 10, "y": 20})
    assert screen["units"] == "pixel"
    assert screen["physical_depth"] is False
    assert screen["depth"] is None
    uncalibrated = physical_anchor({"space": "world", "entity": "pan"})
    assert uncalibrated["status"] == "blocked"


def test_invariance_without_tasks_is_blocked_and_a_dilemma_has_no_single_score():
    assert invariance_eval([])["developmental_stage"] is None
    assert invariance_eval([])["status"] == "blocked"
    scored = invariance_eval([{"id": "new-object", "held": True}])
    assert scored["developmental_stage"] is None
    dilemma = value_dilemma([{"name": "care"}, {"name": "honesty"}])
    assert dilemma["single_moral_score"] is None
    assert dilemma["automatic_verdict"] is False
    assert len(dilemma["rubric"]) == 2
