# -*- coding: utf-8 -*-
"""Explicit scene ranking. v1 only knows kitchen, and only when the caller names it."""

from __future__ import annotations

import math
import json
import logging
import os
from pathlib import Path
from typing import Any

# Package resource is the single default registry; malformed configuration fails to neutral.
try:
    KITCHEN_V1: dict[str, Any] = json.loads(
        (Path(__file__).resolve().parents[1] / "resources/retrieval-scenes.json").read_text(encoding="utf-8-sig")
    )["scenes"]["kitchen"]
except (OSError, ValueError, KeyError, TypeError):
    KITCHEN_V1 = {}
ALPHA_CAP = 0.20
_SCENE_KEYS = {
    "id",
    "revision",
    "positive_features",
    "negative_features",
    "positive_domains",
    "negative_domains",
    "alpha",
    "max_candidates",
}


def accept_scene(raw: dict[str, Any] | None) -> tuple[dict[str, Any] | None, str | None]:
    """Reject the whole scene when any field is illegal. Do not repair it in place."""
    if not isinstance(raw, dict) or set(raw) - _SCENE_KEYS:
        return None, "invalid_scene"
    alpha = raw.get("alpha")
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not math.isfinite(float(alpha)):
        return None, "invalid_scene"
    if not 0 <= float(alpha) <= ALPHA_CAP:
        return None, "invalid_scene"
    for key in ("positive_features", "negative_features"):
        words = raw.get(key)
        if not isinstance(words, list) or not words or any(not isinstance(word, str) or not word for word in words):
            return None, "invalid_scene"
    for key in ("positive_domains", "negative_domains"):
        domains = raw.get(key) or []
        if not isinstance(domains, list) or any(not isinstance(word, str) or not word for word in domains):
            return None, "invalid_scene"
    limit = raw.get("max_candidates")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        return None, "invalid_scene"
    return dict(raw), None


def resolve_scene(scene_id: str | None, scene_version: str | None = None) -> tuple[dict[str, Any] | None, str | None]:
    if not scene_id:
        return None, None
    if scene_id != "kitchen":
        logging.getLogger(__name__).warning("unknown_scene: %s", scene_id)
        return None, "unknown_scene"
    raw = KITCHEN_V1
    config = os.environ.get("MNEMOSYNE_SCENE_CONFIG")
    if config:
        try:
            raw = json.loads(Path(config).read_text(encoding="utf-8-sig"))["scenes"][scene_id]
        except (OSError, ValueError, KeyError, TypeError):
            logging.getLogger(__name__).warning("invalid_scene_config")
            return None, "invalid_scene"
    scene, error = accept_scene(raw)
    if error or not isinstance(scene.get("id"), str) or scene["id"] != scene_id or not scene.get("revision"):
        logging.getLogger(__name__).warning("invalid_scene_config")
        return None, "invalid_scene"
    if scene_version and scene_version != scene["revision"]:
        return None, "scene_version_mismatch"
    return scene, None


def alignment(item: dict[str, Any], scene: dict[str, Any]) -> tuple[float, str, list[str]]:
    text = str(item.get("content") or "")
    domain = str(item.get("domain") or (item.get("metadata") or {}).get("domain") or "")
    hits: list[str] = []
    pos = False
    neg = False
    for word in scene["positive_features"]:
        if word and word in text:
            pos = True
            hits.append(word)
    for word in scene["negative_features"]:
        if word and word in text:
            neg = True
            hits.append(word)
    if domain and domain in set(scene.get("positive_domains") or []):
        pos = True
        hits.append(f"domain:{domain}")
    if domain and domain in set(scene.get("negative_domains") or []):
        neg = True
        hits.append(f"domain:{domain}")
    if pos and neg:
        return 0.0, "ambiguous", hits
    if pos:
        return 1.0, "positive", hits
    if neg:
        return -1.0, "negative", hits
    return 0.0, "neutral", hits


def _fusion_base(item: dict[str, Any]) -> float | None:
    raw = item.get("fusion_score")
    if raw is None and isinstance(item.get("fusion"), dict):
        raw = item["fusion"].get("fusion_score")
    if isinstance(raw, (int, float)) and math.isfinite(float(raw)) and float(raw) >= 0:
        return float(raw)
    return None


def rank_scene(items: list[dict[str, Any]], scene: dict[str, Any]) -> list[dict[str, Any]]:
    bases = [_fusion_base(item) for item in items]
    finite = [value for value in bases if value is not None]
    max_base = max(finite) if finite else 0.0
    alpha = float(scene["alpha"])
    decorated: list[tuple[float, int, dict[str, Any]]] = []
    for index, item in enumerate(items):
        base = bases[index]
        align, why, hits = alignment(item, scene)
        if base is None:
            delta = 0.0
            final = None
            why = "no_base_score"
        else:
            delta = alpha * align * max_base
            final = base + delta
        item["scene_ranking"] = {
            "base_score": base,
            "alignment": align,
            "delta": delta,
            "final_score": final,
            "feature_refs": hits,
            "reason": why,
            "revision": scene["revision"],
            "confidence_unchanged": True,
        }
        decorated.append((final if final is not None else -1.0, -index, item))
    decorated.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [item for _, _, item in decorated]
