"""Versioned cognition policy. It does not own shallow-memory lifetimes."""

from __future__ import annotations

import json
from pathlib import Path

_SHALLOW_KEYS = {
    "temporary_days",
    "prompt_until_days",
    "impression_until_days",
    "extraction_interval_hours",
    "keyword_limit",
}


def load_cognition_policy(path: Path | None = None) -> dict:
    source = path or Path(__file__).resolve().parents[1] / "resources" / "cognition_policy.json"
    policy = json.loads(source.read_text(encoding="utf-8-sig"))
    overlap = _SHALLOW_KEYS & set(policy)
    if overlap or policy.get("resource") != "cognition_policy":
        raise ValueError("cognition_policy must stay separate from shallow-memory lifetimes")
    if policy.get("scene", {}).get("infer_from_query") is not False:
        raise ValueError("scene is not inferred from the query")
    if policy.get("error", {}).get("caller_may_declare_pass") is not False:
        raise ValueError("the caller cannot declare a prediction passed")
    return policy
