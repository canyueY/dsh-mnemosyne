from datetime import datetime, timedelta, timezone

from cognitive_memory.prediction import (
    dequeue,
    fast_path,
    record_ledger,
    record_observation,
    register_prediction,
    run_until_budget,
    score_error,
)
from cognitive_memory.prediction.loop import decide_rerun


def _prediction():
    return register_prediction(
        {
            "target": "pan",
            "expected": "on-stove",
            "probability": 0.7,
            "metric": "brier",
            "calibration_version": "cal-1",
        },
        now=datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc),
    )


def test_prediction_is_sealed_before_the_observation():
    prediction = _prediction()
    assert prediction["claim_confidence"] is None
    assert prediction["sealed"] is True
    denied = record_observation(prediction, {"probability": 0.1, "observed_at": "2026-11-28T12:01:00+00:00"})
    assert denied["ok"] is False
    assert denied["detail"] == "prediction_sealed"
    assert denied["prediction"]["probability"] == 0.7
    early = record_observation(prediction, {"observed_at": "2026-11-28T11:00:00+00:00", "value": 1})
    assert early["detail"] == "observation_before_prediction"
    kept = record_observation(
        prediction,
        {"observed_at": "2026-11-28T12:01:00+00:00", "value": 1, "evidence_refs": ["ev-1"]},
    )
    assert kept["ok"] is True
    assert kept["prediction"] == prediction
    assert kept["observation"]["evidence_refs"] == ["ev-1"]


def test_error_uses_the_registered_metric_and_masks_missing_values():
    prediction = _prediction()
    wrong = score_error(prediction, {"metric": "other", "value": 1})
    assert wrong["detail"] == "metric_not_registered"
    missing = score_error(prediction, {"value": None})
    assert missing["missing_mask"] == ["pan"]
    assert missing["error"] is None
    assert missing["claim_confidence"] is None
    assert missing["calibration_version"] == "cal-1"
    scored = score_error(prediction, {"value": 0.2, "severe_at": 0.4})
    assert scored["metric"] == "brier"
    assert scored["severe"] is True


def test_light_error_does_not_rerun_every_stage_and_severe_error_registers_the_next_prediction():
    prediction = _prediction()
    light = score_error(prediction, {"value": 0.6, "severe_at": 0.5})
    light_plan = decide_rerun(prediction, light)
    assert light_plan["full_rerun"] is False
    assert light_plan["stages"] == ["group", "output"]
    assert light_plan["next_prediction"] is None
    severe = score_error(prediction, {"value": 0.0, "severe_at": 0.5})
    severe_plan = decide_rerun(prediction, severe, now=datetime(2026, 11, 28, 12, 5, tzinfo=timezone.utc))
    assert severe_plan["stages"] == ["parse", "group", "direct_evidence", "prior_context", "output"]
    assert severe_plan["next_prediction"]["prediction_id"] != prediction["prediction_id"]
    assert prediction["probability"] == 0.7


def test_any_budget_limit_stops_and_keeps_evidence():
    start = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    steps = [{"tokens": 3, "tools": 1}, {"tokens": 3, "tools": 1}]
    stopped = run_until_budget(
        steps, max_runs=5, deadline=start + timedelta(minutes=5), token_budget=4, tool_budget=5,
        evidence_refs=["ev-1"], now=start,
    )
    assert stopped["reason"] == "token"
    assert stopped["completed"] == [steps[0]]
    assert stopped["evidence_refs"] == ["ev-1"]
    tools = run_until_budget(
        [{"tokens": 1, "tools": 2}], max_runs=5, deadline=start + timedelta(minutes=5),
        token_budget=10, tool_budget=1, evidence_refs=["ev-2"], now=start,
    )
    assert tools["reason"] == "tool"
    assert tools["evidence_refs"] == ["ev-2"]
    late = run_until_budget(
        steps, max_runs=5, deadline=start, token_budget=10, tool_budget=5, evidence_refs=["ev-3"],
        now=start,
    )
    assert late["reason"] == "deadline"
    assert late["completed"] == []


def test_attention_uses_the_components_and_reserves_a_starved_task():
    start = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    urgent = {"task_id": "urgent", "urgency": 5, "novelty": 0, "familiarity": 0, "waiting_since": start}
    starved = {"task_id": "quiet", "urgency": 0, "novelty": 0, "familiarity": 1, "waiting_since": start - timedelta(minutes=2)}
    result = dequeue([urgent, starved], now=start)
    assert result["order"][0] == "quiet"
    assert result["reserved_for_starvation"] == "quiet"
    assert result["familiarity_is_preference"] is False


def test_ledger_separates_estimate_from_a_hard_cap_and_can_cancel():
    open_row = record_ledger({"allocated": 10, "consumed": 4, "estimated": 6})
    assert open_row["hard_cap_from_estimate"] is False
    assert open_row["allocated"] == 10
    assert open_row["consumed"] == 4
    assert record_ledger({"state": "cancelled"})["state"] == "cancelled"
    assert record_ledger({"state": "resumed"})["state"] == "resumed"


def test_fast_path_bypasses_match_only_after_checks_and_upgrades_on_counterevidence():
    missing = fast_path({"permission": True})
    assert missing["ok"] is False
    assert missing["path"] == "full"
    fast = fast_path({"permission": True, "source_ref": "obs-1", "counterevidence": []})
    assert fast["bypass_match"] is True
    assert fast["checks"]["counterevidence_checked"] is True
    upgraded = fast_path({"permission": True, "source_ref": "obs-1", "counterevidence": ["ev-1"], "high_impact": True})
    assert upgraded["path"] == "full"
    assert upgraded["bypass_match"] is False
    assert upgraded["upgrade_reason"] == "high_impact_or_counterevidence"
