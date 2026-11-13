# -*- coding: utf-8 -*-
"""Versioned write admission. The env selects a profile; it cannot add capabilities."""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from typing import Any, Iterator

_CAPABILITY: ContextVar[str] = ContextVar("mnemosyne_write_capability", default="")
_PROFILE_PATH = Path(__file__).resolve().parents[1] / "resources" / "write_profile_restricted.json"


class WriteProfileError(PermissionError):
    def __init__(self, code: str = "write_not_allowlisted", *, capability: str = "") -> None:
        self.code = code
        self.capability = capability or "unscoped"
        super().__init__(code)


def profile_name() -> str:
    import os

    raw = str(os.environ.get("DSH_MEMORY_WRITE_PROFILE", "") or "").strip().lower()
    if raw in {"", "open"}:
        return "open"
    if raw == "restricted":
        return "restricted"
    raise WriteProfileError("write_profile_unknown")


def restricted_allowlist() -> dict[str, Any]:
    payload = json.loads(_PROFILE_PATH.read_text(encoding="utf-8"))
    allow = tuple(str(item) for item in payload.get("allow") or [])
    return {
        "profile": "restricted",
        "version": int(payload.get("version") or 0),
        "allow": allow,
    }


def profile_restricted() -> bool:
    return profile_name() == "restricted"


def assert_business_write() -> None:
    """Reject a business commit before SQL when the restricted profile is selected."""
    if not profile_restricted():
        return
    spec = restricted_allowlist()
    capability = _CAPABILITY.get()
    if capability and capability in spec["allow"]:
        return
    raise WriteProfileError("write_not_allowlisted", capability=capability or "unscoped")


@contextmanager
def allow_write(capability: str) -> Iterator[None]:
    token = _CAPABILITY.set(str(capability))
    try:
        yield
    finally:
        _CAPABILITY.reset(token)


def writes(capability: str):
    """Mark one function as a single business capability, including its nested commits."""

    def decorate(fn):
        @wraps(fn)
        def wrapped(*args: Any, **kwargs: Any):
            with allow_write(capability):
                return fn(*args, **kwargs)

        return wrapped

    return decorate


def refuse_raw_overwrite(command: str) -> bool:
    """True when a file-level database replacement must stop. Restricted mode has no such capability."""
    if not profile_restricted():
        return False
    raise WriteProfileError("write_not_allowlisted", capability=command)
