from datetime import datetime, timedelta, timezone

from cognitive_memory.perception import correct, explanation_lock, perceive


def test_text_run_keeps_source_and_is_not_verified():
    run = perceive({"text": "铁锅在灶台上。钥匙很短。", "media_refs": ["shot-1"]})
    assert run["verified"] is False
    assert run["automatic_perception"] is False
    assert run["provider_mode"] == "unavailable"
    assert run["status"] == "partial"
    assert run["source_text"] == "铁锅在灶台上。钥匙很短。"
    names = [stage["stage"] for stage in run["stages"]]
    assert names == ["parse", "group", "direct_evidence", "prior_context", "output"]
    kinds = {item["kind"] for item in run["stages"][1]["clusters"]}
    assert kinds == {"text", "visual"}
    assert run["stages"][3]["status"] == "skipped"
    assert "铁锅在灶台上" in run["stages"][4]["kept_text"]


def test_media_without_provider_does_not_invent_a_description():
    run = perceive({"media_refs": ["shot-1"]})
    assert run["status"] == "failed"
    assert run["provider_mode"] == "unavailable"
    assert run["stages"][4]["visual_items"] == []


def test_mock_provider_stays_mock():
    def provider(_payload):
        return {"mode": "mock", "items": [{"label": "stand-in"}]}

    run = perceive({"text": "铁锅在灶台上。", "media_refs": ["shot-1"]}, provider=provider)
    assert run["provider_mode"] == "mock"
    assert run["status"] == "partial"
    assert run["verified"] is False


def test_repeated_low_information_drops_priority_without_deleting_the_short_fact():
    run = perceive({
        "text": "钥匙很短。",
        "media_refs": ["shot-1", "shot-2"],
        "repeats": {"shot-1": 4},
        "low_information": ["shot-1"],
    })
    clusters = {item["id"]: item for item in run["stages"][1]["clusters"]}
    assert clusters["visual-0"]["priority"] == 0.25
    assert clusters["visual-1"]["priority"] == 1.0
    assert run["stages"][4]["kept_text"] == ["钥匙很短"]


def test_sequence_gap_is_inferred_and_the_source_sequence_stays():
    sequence = ["拿起", None, "放下"]
    run = perceive({"text": "拿起。放下。", "sequence": sequence})
    assert run["hypotheses"][0]["inferred"] is True
    assert run["hypotheses"][0]["evidence"] is False
    assert run["hypotheses"][0]["sequence_gaps"] == [1]
    assert run["hypotheses"][0]["source_sequence"] == sequence
    assert run["source_text"] == "拿起。放下。"


def test_missing_slot_is_inferred_and_not_evidence():
    run = perceive({"text": "铁锅在灶台上。", "slots": [{"name": "heat", "value": None}], "unknown": True})
    assert run["status"] == "partial"
    assert run["hypotheses"][0]["inferred"] is True
    assert run["hypotheses"][0]["evidence"] is False
    assert run["hypotheses"][0]["missing_slots"] == ["heat"]
    assert run["source_text"] == "铁锅在灶台上。"


def test_direct_check_keeps_alternatives_ambiguous_without_a_schema():
    run = perceive({"text": "铁锅在灶台上。", "alternatives": ["pan", "pot"]})
    direct = run["stages"][2]
    assert direct["schema_required"] is False
    assert direct["match"] == "ambiguous"
    assert direct["alternatives"] == ["pan", "pot"]


def test_patch_parse_error_restarts_at_parse_and_supersedes():
    original = perceive({"text": "旧句子。"})
    result = correct(original, {"parse_error": True, "text": "新句子。"})
    assert result["previous"]["status"] == "superseded"
    assert result["run"]["rerun_stages"][0] == "parse"
    assert result["run"]["parent_run_id"] == original["run_id"]
    assert result["run"]["source_text"] == "新句子。"


def test_patch_without_parse_error_recalculates_group_context_and_output():
    original = perceive({"text": "铁锅在灶台上。"})
    result = correct(original, {"text": "铁锅在灶台上。"})
    assert result["previous"]["status"] == "superseded"
    assert result["run"]["rerun_stages"] == ["group", "prior_context", "output"]


def test_repeated_low_information_drops_priority_and_keeps_short_fact():
    run = perceive({
        "text": "钥匙很短。",
        "media_refs": ["shot-1", "shot-2"],
        "repeats": {"shot-1": 4},
        "low_information": ["shot-1"],
    })
    visual = {item["source_refs"][0]: item["priority"] for item in run["stages"][1]["clusters"] if item["kind"] == "visual"}
    assert visual["shot-1"] < visual["shot-2"]
    assert "钥匙很短" in run["stages"][4]["kept_text"]


def test_sequence_gap_is_inferred_and_source_stays():
    sequence = ["点火", None, "出锅"]
    run = perceive({"text": "铁锅在灶台上。", "sequence": sequence, "unknown": True})
    assert run["hypotheses"][0]["inferred"] is True
    assert run["hypotheses"][0]["evidence"] is False
    assert run["hypotheses"][0]["sequence_gaps"] == [1]
    assert run["hypotheses"][0]["source_sequence"] == sequence
    assert run["source_text"] == "铁锅在灶台上。"


def test_explanation_lock_breaks_on_version():
    run = perceive({"text": "铁锅在灶台上。"})
    start = datetime(2026, 11, 28, tzinfo=timezone.utc)
    broken = explanation_lock(
        run,
        expires_at=start + timedelta(seconds=30),
        now=start,
        run_version=2,
        expected_version=1,
    )
    assert broken["authorization"] is False
    assert broken["reason"] == "version"


def test_explanation_lock_breaks_and_is_not_authorization():
    run = perceive({"text": "铁锅在灶台上。"})
    start = datetime(2026, 11, 28, tzinfo=timezone.utc)
    held = explanation_lock(run, expires_at=start + timedelta(seconds=30), now=start)
    assert held["authorization"] is False
    assert held["broken"] is False
    expired = explanation_lock(run, expires_at=start + timedelta(seconds=30), now=start + timedelta(seconds=30))
    assert expired["broken"] is True
    assert expired["reason"] == "expired"
    countered = explanation_lock(run, expires_at=start + timedelta(seconds=30), now=start, counterevidence=["ev-1"])
    assert countered["reason"] == "counterevidence"
    revoked = explanation_lock(run, expires_at=start + timedelta(seconds=30), now=start, revoked=True)
    assert revoked["reason"] == "revoked"
    version = explanation_lock(
        run, expires_at=start + timedelta(seconds=30), now=start, run_version=2, expected_version=1
    )
    assert version["reason"] == "version"
    assert version["authorization"] is False
