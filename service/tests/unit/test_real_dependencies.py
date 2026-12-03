import hashlib

import pytest

from cognitive_memory.demonstration.social import align_modalities, prepare_reproduction
from cognitive_memory.grounding.value import embedding_record, invariance_eval, physical_anchor
from cognitive_memory.verification.real_dependencies import artifact, compare_scene_prior, score_tasks
from cognitive_memory.perception import perceive


def task(name="one", family="new_object", prediction=1):
    return {"id": name, "family": family, "prediction": prediction, "expected": 1,
            "split": "held_out", "source_refs": ["fixture:test"]}


def test_forged_media_flag_and_receipt_cannot_pass():
    assert not align_modalities({"real_media": True})["ok"]
    result = prepare_reproduction({"skill": "copy", "authorized": True, "tool_receipt": {"success": True}})
    assert not result["executed"]


def test_host_receipt_is_resolved_and_bound_to_task():
    receipt = {"receipt_id": "one", "operation": "copy", "task_id": "task", "result_ref": "file",
               "result_sha256": "digest", "exit_code": 0, "verified_result": True}
    body = {"skill": "copy", "authorized": True, "tool_receipt": "one", "task_id": "task"}
    assert prepare_reproduction(body, receipt_resolver=lambda _: receipt)["executed"]
    assert not prepare_reproduction({**body, "task_id": "different"}, receipt_resolver=lambda _: receipt)["executed"]
    assert not prepare_reproduction(body, receipt_resolver=lambda _: {**receipt, "exit_code": 1})["executed"]


def test_artifact_hash_is_recomputed(tmp_path):
    path = tmp_path / "frame"
    path.write_bytes(b"source")
    assert artifact(path, source_ref="source:one")["sha256"] == hashlib.sha256(b"source").hexdigest()
    with pytest.raises(ValueError):
        artifact(path, source_ref="")


def test_alignment_checks_timing_hash_and_matched_ablation(tmp_path):
    path = tmp_path / "frame"
    path.write_bytes(b"source")
    frame = {**artifact(path, source_ref="source:one"), "time_seconds": 0}
    body = {"real_media": True, "frames": [frame], "steps": [{"text": "copy", "start": 0, "end": 1}],
            "ablations": {mode: [task()] for mode in ("dual", "visual_only", "language_only")}}
    assert align_modalities(body)["ok"]
    assert not align_modalities(body)["proves_dual_advantage"]
    body["ablations"]["dual"] = [task("different")]
    assert not align_modalities(body)["ok"]
    body["ablations"]["dual"] = [task()]
    body["steps"][0]["start"] = 2
    assert not align_modalities(body)["ok"]
    body["steps"][0]["start"] = 0
    path.write_bytes(b"tampered")
    assert not align_modalities(body)["ok"]


def test_model_metadata_without_finite_paired_vectors_is_blocked():
    body = {"provider": "test", "model": "fixture", "dim": 2, "version": "v1", "source_refs": ["fixture:test"]}
    assert not embedding_record(body)["ok"]
    assert embedding_record({**body, "vectors": {"image": [1, 0], "text": [0, 1]}})["ok"]
    for invalid in ([0, 0], [1], [float("nan"), 1]):
        assert not embedding_record({**body, "vectors": {"image": invalid, "text": [0, 1]}})["ok"]


def test_physical_calibration_computes_error_and_rejects_screen_units():
    body = {"entity": "fixture", "coordinate_frame": "camera", "units": "mm",
            "transform": [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]],
            "reference_points": [[0, 0, 5], [1, 0, 5], [0, 1, 5]],
            "estimated_points": [[0, 0, 7], [1, 0, 7], [0, 1, 7]], "source_refs": ["fixture:test"], "error": 0}
    assert physical_anchor(body)["rmse"] == 2
    assert not physical_anchor({**body, "units": "pixel"})["ok"]
    assert not physical_anchor({**body, "reference_points": [[0, 0, float("nan")]] * 3})["ok"]
    assert not physical_anchor({**body, "transform": "identity"})["ok"]


def test_claimed_pass_and_training_rows_cannot_prove_invariance():
    assert not invariance_eval([{"held": True}])["ok"]
    rows = [task(family, family) for family in ("new_object", "transformation", "composition")]
    assert invariance_eval(rows)["accuracy"] == 1
    rows[0]["prediction"] = 2
    assert invariance_eval(rows)["accuracy"] == pytest.approx(2 / 3)
    assert invariance_eval(rows)["training_exclusion"] == "unknown"
    rows[0]["split"] = "train"
    assert not invariance_eval(rows)["ok"]
    assert not score_tasks([task(prediction=None)])["ok"]
    assert not score_tasks([task(), task()])["ok"]
    assert score_tasks([task(prediction=True)])["accuracy"] == 0


def test_network_budget_flag_does_not_claim_a_network_call():
    body = {"text": "scene", "allow_external": True, "budget": 1}
    assert perceive(body)["stages"][3]["status"] == "unavailable"
    source = {"source_ref": "https://example.test/document", "sha256": "fixture"}
    result = perceive(body, external_provider=lambda _: {"source_refs": [source]})
    assert result["stages"][3]["source_refs"] == [source]
    assert result["stages"][3]["status"] == "used"
    def forbidden(_):
        raise AssertionError("must not call a provider without budget")
    assert perceive({**body, "budget": 0}, external_provider=forbidden)["stages"][3]["status"] == "skipped"


def test_visual_counterevidence_keeps_prior_and_uncertainty():
    result = compare_scene_prior("kitchen", {"kitchen": .1, "outdoors": .3}, source_refs=["fixture"], margin=.02)
    assert result["prior_disposition"] == "challenged"
    assert result["prior"] == "kitchen"
    assert result["relations"][0]["relation_type"] == "contradicts"
    assert result["verified"] is False
    tied = compare_scene_prior("kitchen", {"kitchen": .3, "outdoors": .3}, source_refs=["fixture"], margin=.02)
    assert tied["prior_disposition"] == "unresolved"
    assert compare_scene_prior("kitchen", {"kitchen": .1, "outdoors": float("nan")}, source_refs=["fixture"], margin=.02)["status"] == "blocked"
