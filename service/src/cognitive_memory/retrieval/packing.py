# -*- coding: utf-8 -*-
"""Pack a finished retrieval snapshot. This does not search again."""

from __future__ import annotations

from typing import Any

from cognitive_memory.retrieval.context_budget import estimate_tokens_chars
from cognitive_memory.retrieval.pipeline import _brief_from_fragments

DEFAULT_TOKEN_BUDGET = 1200
_HYPOTHESIS = {"inference", "inferred_signal", "summary", "generated"}


def _fragment(item: dict[str, Any]) -> dict[str, Any]:
    meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
    raw = item.get("epistemic") or meta.get("epistemic")
    if raw in _HYPOTHESIS:
        epistemic = "hypothesis"
    elif item.get("epistemic_status"):
        epistemic = str(item.get("epistemic_status"))
    else:
        epistemic = "unverified_record"
    tags = [str(tag) for tag in (item.get("tags") or []) if tag]
    item_type = item.get("type")
    if item_type and str(item_type) not in tags:
        tags.insert(0, str(item_type))
    if epistemic not in tags:
        tags.append(epistemic)
    negated = bool(item.get("negated") or meta.get("negated") or meta.get("negation"))
    if negated and "negated" not in tags:
        tags.append("negated")
    expires_at = item.get("expires_at") or meta.get("expires_at")
    if expires_at and "expiry" not in tags:
        tags.append("expiry")
    return {
        "id": item.get("id"),
        "type": item_type,
        "content": str(item.get("content") or ""),
        "version": item.get("version"),
        "source_ids": list(item.get("source_ids") or []),
        "epistemic_status": epistemic,
        "tags": tags,
        "expires_at": expires_at,
    }


def pack_snapshot(items: list[dict[str, Any]], *, token_budget: int | None = None) -> dict[str, Any]:
    budget = DEFAULT_TOKEN_BUDGET if token_budget is None else int(token_budget)
    if not items:
        return {
            "fragments": [],
            "brief": "",
            "token_estimate": 0,
            "order": [],
            "fits": None,
            "reason_codes": [],
        }
    chosen: list[dict[str, Any]] = []
    for item in items:
        frag = _fragment(item)
        trial = [*chosen, frag]
        brief = _brief_from_fragments(trial)
        if estimate_tokens_chars(brief) > budget:
            continue
        frag["order"] = len(chosen)
        chosen.append(frag)
    if not chosen:
        return {
            "fragments": [],
            "brief": "",
            "token_estimate": 0,
            "order": [],
            "fits": False,
            "reason_codes": ["budget_insufficient"],
        }
    brief = _brief_from_fragments(chosen)
    return {
        "fragments": chosen,
        "brief": brief,
        "token_estimate": estimate_tokens_chars(brief),
        "order": [frag["id"] for frag in chosen],
        "fits": True,
    }
