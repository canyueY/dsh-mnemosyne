# -*- coding: utf-8 -*-
"""Versioned write admission. The env selects a profile; it cannot add capabilities."""

from __future__ import annotations

import hashlib
import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from pathlib import Path
from typing import Any, Iterator

_CAPABILITY: ContextVar[str] = ContextVar("mnemosyne_write_capability", default="")
_PROFILE_PATH = Path(__file__).resolve().parents[1] / "resources" / "write_profile_restricted.json"
_LATCH: str | None = None
_ALLOW: frozenset[str] | None = None
REQUIRED_CAPABILITIES = frozenset({
    "identity.agent.register",
    "identity.grant.issue",
    "identity.grant.revoke",
    "identity.audit.append",
})
WHITELIST_SHA256 = "80b8f6d5a55a6cadc0be340485f972b8c8bb7a3aa36dc5bcf7d38f82a2f85a55"
WHITELIST_VERSION = 1


class WriteProfileError(PermissionError):
    def __init__(self, code: str = "write_not_allowlisted", *, capability: str = "") -> None:
        self.code = code
        self.capability = capability or "unscoped"
        super().__init__(code)


def profile_name() -> str:
    """Return the process latch when armed. A later env change cannot widen it."""
    if _LATCH is not None:
        return _LATCH
    return _profile_from_env()


def _profile_from_env() -> str:
    import os

    raw = str(os.environ.get("DSH_MEMORY_WRITE_PROFILE", "") or "").strip().lower()
    if raw in {"", "open"}:
        return "open"
    if raw == "restricted":
        return "restricted"
    raise WriteProfileError("write_profile_unknown")


def latch_profile(name: str) -> str:
    """Freeze the process mode. Restricted cannot later become open."""
    global _ALLOW, _LATCH
    if name not in {"open", "read_only", "restricted"}:
        raise WriteProfileError("write_profile_unknown")
    if _LATCH is not None and _LATCH != name:
        raise WriteProfileError("profile_latch_conflict")
    if name == "restricted":
        verified = verify_restricted_whitelist()
        _ALLOW = frozenset(verified["allow"])
    _LATCH = name
    return name


def reset_profile_latch_for_tests() -> None:
    global _ALLOW, _LATCH
    _LATCH = None
    _ALLOW = None


def verify_restricted_whitelist() -> dict[str, Any]:
    import hashlib

    raw = _PROFILE_PATH.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != WHITELIST_SHA256:
        raise WriteProfileError("whitelist_mismatch")
    spec = restricted_allowlist()
    if int(spec["version"]) != WHITELIST_VERSION or set(spec["allow"]) != set(REQUIRED_CAPABILITIES):
        raise WriteProfileError("whitelist_mismatch")
    return {**spec, "sha256": digest}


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
    if profile_name() != "restricted":
        return
    if _ALLOW is None:
        latch_profile("restricted")
    capability = _CAPABILITY.get()
    if capability and _ALLOW is not None and capability in _ALLOW:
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


def arm_restricted_startup(*, data_dir: str, expect_commit: str, repo: Path, mcp: bool) -> dict[str, str]:
    """Fail closed. A missing field does not start the historical open mode."""
    import os
    import subprocess

    if not str(data_dir or "").strip():
        raise WriteProfileError("startup_intent_incomplete", capability="data_dir")
    if mcp:
        raise WriteProfileError("startup_intent_incomplete", capability="mcp")
    if _profile_from_env() != "restricted":
        raise WriteProfileError("startup_intent_incomplete", capability="write_profile")
    expected = str(expect_commit or "").strip()
    if len(expected) < 7:
        raise WriteProfileError("startup_intent_incomplete", capability="expect_commit")
    try:
        head = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise WriteProfileError("commit_unreadable") from exc
    if head != expected and not (len(expected) >= 7 and head.startswith(expected)):
        raise WriteProfileError("commit_mismatch", capability=head)
    os.environ["DSH_MEMORY_SHALLOW"] = "0"
    os.environ["DSH_MEMORY_WRITE_PROFILE"] = "restricted"
    latch_profile("restricted")
    verified = verify_restricted_whitelist()
    return {"commit": head, "whitelist_version": str(verified["version"]), "whitelist_sha256": verified["sha256"]}


def refuse_raw_overwrite(command: str) -> bool:
    """True when a file-level database replacement must stop. Restricted mode has no such capability."""
    if not profile_restricted():
        return False
    raise WriteProfileError("write_not_allowlisted", capability=command)
