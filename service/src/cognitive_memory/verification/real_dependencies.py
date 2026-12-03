"""Offline evidence measurements. These do not grant Bank verification or deployment.

Inputs must be collected by a trusted runner; JSON fields alone cannot authenticate
a provider or host. Missing provenance is never replaced with a default scope/time.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any


def artifact(path: str | Path, *, source_ref: str, version: str | None = None) -> dict[str, Any]:
    path = Path(path)
    if not source_ref or not path.is_file():
        raise ValueError("source_ref and an existing file are required")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return {"path": str(path.resolve()), "source_ref": source_ref,
            "sha256": digest.hexdigest(), "bytes": path.stat().st_size,
            "version": version, "event_time": None, "scope": None}


def score_tasks(tasks: list[dict[str, Any]], *, required_families: tuple[str, ...] = ()) -> dict[str, Any]:
    """Exact predictions, never a caller-supplied `held`/`passed` flag.

The runner must keep expected answers out of model requests. `held_out` refers
only to this experiment; foundation-model training exclusion is separate.
"""
    results = []
    seen = set()
    for task in tasks:
        required = ("id", "family", "source_refs", "prediction", "expected", "split")
        if any(k not in task for k in required) or not task.get("source_refs"):
            return {"ok": False, "status": "blocked", "detail": "task_evidence_required", "developmental_stage": None}
        if not isinstance(task["id"], str) or not task["id"] or task["id"] in seen:
            return {"ok": False, "status": "blocked", "detail": "unique_task_id_required", "developmental_stage": None}
        seen.add(task["id"])
        if task["prediction"] is None or task["split"] != "held_out":
            return {"ok": False, "status": "blocked", "detail": "held_out_prediction_required", "developmental_stage": None}
        results.append({"id": task["id"], "family": task["family"],
                        "held": json.dumps(task["prediction"], sort_keys=True) == json.dumps(task["expected"], sort_keys=True),
                        "source_refs": task["source_refs"]})
    missing = sorted(set(required_families) - {r["family"] for r in results})
    if not results or missing:
        return {"ok": False, "status": "blocked", "detail": "task_family_missing", "missing": missing, "developmental_stage": None}
    return {"ok": True, "status": "measured", "results": results,
            "accuracy": sum(r["held"] for r in results) / len(results),
            "count": len(results), "training_exclusion": "unknown",
            "developmental_stage": None, "confidence": None}


def alignment(record: dict[str, Any]) -> dict[str, Any]:
    frames, steps = record.get("frames") or [], record.get("steps") or []
    ablations = record.get("ablations") or {}
    if not frames or not steps or set(ablations) != {"dual", "visual_only", "language_only"}:
        return {"ok": False, "status": "blocked", "detail": "frames_steps_and_ablations_required", "ablation": None}
    try:
        times = [float(f["time_seconds"]) for f in frames]
        if any(not math.isfinite(t) or t < 0 for t in times) or times != sorted(times):
            raise ValueError("invalid frame times")
        for frame in frames:
            measured = artifact(frame["path"], source_ref=frame["source_ref"])
            if measured["sha256"] != frame["sha256"]:
                raise ValueError("frame digest mismatch")
        for step in steps:
            start, end = float(step["start"]), float(step["end"])
            if not step["text"] or not 0 <= start <= end or not any(start <= t <= end for t in times):
                raise ValueError("unaligned step")
        scored = {mode: score_tasks(rows) for mode, rows in ablations.items()}
        ids = [{r["id"] for r in rows} for rows in ablations.values()]
        gold = [{r["id"]: (r.get("expected"), r.get("family")) for r in rows} for rows in ablations.values()]
        if any(not r["ok"] for r in scored.values()) or any(s != ids[0] for s in ids) or any(g != gold[0] for g in gold):
            raise ValueError("ablation tasks do not match")
    except (KeyError, TypeError, ValueError, OSError):
        return {"ok": False, "status": "blocked", "detail": "invalid_alignment_evidence", "ablation": None}
    return {"ok": True, "status": "measured", "ablation": scored,
            "frame_count": len(frames), "step_count": len(steps), "confidence": None,
            "proves_dual_advantage": scored["dual"]["accuracy"] > max(scored["visual_only"]["accuracy"], scored["language_only"]["accuracy"])}


def calibration(body: dict[str, Any]) -> dict[str, Any]:
    """Measure physical residuals on independent reference points in explicit units."""
    required = ("entity", "coordinate_frame", "units", "transform", "source_refs", "reference_points", "estimated_points")
    if any(not body.get(k) for k in required):
        return {"ok": False, "status": "blocked", "detail": "calibration_required", "physical_depth": False}
    try:
        if body["units"] not in {"mm", "cm", "m"}:
            raise ValueError("nonphysical units")
        matrix = body["transform"]
        if len(matrix) != 4 or any(len(row) != 4 for row in matrix):
            raise ValueError("4x4 transform required")
        if any(not math.isfinite(float(x)) for row in matrix for x in row) or list(matrix[3]) != [0, 0, 0, 1]:
            raise ValueError("invalid transform")
        truth, estimates = body["reference_points"], body["estimated_points"]
        if len(truth) < 3 or len(truth) != len(estimates):
            raise ValueError("insufficient paired points")
        errors = []
        for expected, predicted in zip(truth, estimates):
            if len(expected) != 3 or len(predicted) != 3:
                raise ValueError("3D points required")
            p = [sum(float(matrix[i][j]) * float(predicted[j]) for j in range(3)) + float(matrix[i][3]) for i in range(3)]
            values = [float(v) for v in expected] + p
            if any(not math.isfinite(v) for v in values):
                raise ValueError("nonfinite point")
            errors.append(sum((p[i] - float(expected[i])) ** 2 for i in range(3)))
    except (ValueError, TypeError, IndexError):
        return {"ok": False, "status": "blocked", "detail": "invalid_calibration", "physical_depth": False}
    return {"ok": True, "status": "measured", "physical_depth": True,
            "entity": body["entity"], "coordinate_frame": body["coordinate_frame"],
            "units": body["units"], "transform": matrix, "count": len(errors),
            "rmse": math.sqrt(sum(errors) / len(errors)), "source_refs": body["source_refs"],
            "confidence": None, "verified": False}


def compare_scene_prior(prior: str, similarities: dict[str, float], *, source_refs: list[Any], margin: float) -> dict[str, Any]:
    """Keep a scene prior and its competing visual hypothesis; never assert truth.

    Margin is an experiment parameter in similarity units, not calibrated confidence.
    """
    if (prior not in similarities or len(similarities) < 2 or not source_refs
            or not math.isfinite(margin) or margin < 0
            or any(not math.isfinite(v) for v in similarities.values())):
        return {"status": "blocked", "detail": "scene_evidence_required"}
    ordered = sorted(similarities, key=similarities.get, reverse=True)
    winner = ordered[0]
    decisive = similarities[winner] - similarities[ordered[1]] > margin
    opposed = decisive and winner != prior
    return {"status": "Candidate", "prior": prior, "alternatives": ordered,
            "prior_disposition": "challenged" if opposed else "unresolved",
            "inferred": True, "modality": "visual_model_comparison", "confidence": None,
            "similarities": similarities, "margin": margin, "source_refs": source_refs,
            "relations": [{"relation_id": "draft:scene-comparison", "from": f"draft:scene:{winner}",
                "to": f"draft:scene:{prior}", "relation_type": "contradicts" if opposed else "qualifies",
                "direction": "forward", "polarity": "negative" if opposed else "unknown",
                "confidence": None, "valid_from": None, "valid_to": None, "evidence_ids": [],
                "source_refs": source_refs, "audit_ref": None, "scope": None, "status": "candidate", "version": 1}],
            "verified": False, "bank_write": False}
