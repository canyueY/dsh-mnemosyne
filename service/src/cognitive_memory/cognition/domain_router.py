"""Deterministic classification of explicitly supplied CCP request context."""
from typing import Literal

from cognitive_memory.cognition.profile_scope import ProfileScope

Domain = Literal["WCD", "PCD", "shared", "mixed", "unknown"]
_DOMAINS = {"wcd": "WCD", "pcd": "PCD", "shared": "shared"}
_SIGNALS = {
    "work": "WCD", "work_handoff": "WCD", "work_attempt": "WCD", "handoff": "WCD",
    "deployment": "WCD", "review": "WCD",
    "personal": "PCD", "desktop_chat": "PCD", "daily_chat": "PCD",
    "preference": "PCD", "narrative": "PCD", "personal_reflection": "PCD",
    "shared_read": "shared",
}


def route_domain(scope: ProfileScope, *, bank_id: str, task_id: str | None = None,
                 scene: str | None = None, intent: str | None = None) -> Domain:
    """Missing signals remain unknown; a Bank name alone carries no domain."""
    context = dict(scope.context)
    if bank_id != scope.bank or (task_id is not None and context.get("task_id") != task_id):
        return "unknown"
    declared = context.get("domain")
    if declared is not None and declared.lower() not in _DOMAINS:
        return "unknown"
    signals = {value for value in (
        _DOMAINS.get((declared or "").lower()),
        _SIGNALS.get(context.get("scene", "").lower()),
        _SIGNALS.get((scene or "").lower()),
        _SIGNALS.get((intent or "").lower()),
        "WCD" if task_id or context.get("task_id") else None,
    ) if value is not None}
    if len(signals) > 1:
        return "mixed"
    return next(iter(signals), "unknown")
