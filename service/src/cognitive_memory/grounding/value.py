"""Grounding and value records. A hash is a text baseline, and a dilemma has no single moral score."""

from __future__ import annotations

from typing import Any
import math

from cognitive_memory.verification.real_dependencies import calibration, score_tasks


def embedding_record(body: dict[str, Any]) -> dict[str, Any]:
    required = ("provider", "model", "dim", "version")
    missing = [key for key in required if not body.get(key)]
    if missing:
        return {"ok": False, "status": "blocked", "detail": "real_model_required", "missing": missing, "hash_is_baseline": True}
    try:
        dim = body["dim"]
        vectors = body["vectors"]
        if type(dim) is not int or dim <= 0 or set(vectors) != {"image", "text"} or not body.get("source_refs"):
            raise ValueError("paired vectors and sources required")
        for vector in vectors.values():
            if len(vector) != dim or any(not math.isfinite(float(x)) for x in vector) or not any(float(x) != 0 for x in vector):
                raise ValueError("invalid embedding")
    except (KeyError, TypeError, ValueError):
        return {"ok": False, "status": "blocked", "detail": "paired_embeddings_required", "hash_is_baseline": True}
    return {
        "ok": True,
        "status": "measured",
        "verified": False,
        "provider": body["provider"],
        "model": body["model"],
        "dim": body["dim"],
        "version": body["version"],
        "source_refs": body["source_refs"],
        "hash_is_baseline": True,
    }


def physical_anchor(body: dict[str, Any]) -> dict[str, Any]:
    """A 2D screen point stays in pixels and does not become physical depth."""
    if body.get("space") == "screen":
        return {
            "ok": True,
            "units": "pixel",
            "depth": None,
            "physical_depth": False,
            "error": None,
        }
    return calibration(body)


def invariance_eval(tasks: list[dict[str, Any]]) -> dict[str, Any]:
    """An engineering check on supplied tasks. It is not a human developmental stage."""
    if not tasks:
        return {"ok": False, "status": "blocked", "detail": "real_task_set_required", "developmental_stage": None}
    return score_tasks(tasks, required_families=("new_object", "transformation", "composition"))


def value_dilemma(constraints: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "rubric": list(constraints),
        "single_moral_score": None,
        "automatic_verdict": False,
    }
