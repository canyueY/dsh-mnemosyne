# -*- coding: utf-8 -*-
"""Explicit safe startup. Default remains the normal writable service."""

from __future__ import annotations

from collections.abc import Mapping


class StartupReadOnlyError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


# POST routes reviewed as reads. Search and retrieve do not insert.
# agents/check writes an audit row, so it is not included.
READ_ONLY_POST_SUFFIXES = (
    "/memories/search",
    "/retrieve",
    "/evidences/independence",
    "/compat/mem0/search",
)


def rejection_for_request(method: str, path: str, query: Mapping[str, str] | None = None) -> str | None:
    """Return a refusal code before a handler runs. None means the request may proceed."""
    verb = str(method or "").upper()
    route = str(path or "").rstrip("/")
    params = query or {}
    if verb in {"GET", "HEAD", "OPTIONS"}:
        if route.endswith("/cognition/health/probes"):
            flag = str(params.get("include_write_probe", "")).strip().lower()
            if flag in {"1", "true", "yes", "on"}:
                return "write_probe_forbidden"
        return None
    if verb == "POST" and any(route.endswith(suffix) for suffix in READ_ONLY_POST_SUFFIXES):
        return None
    return "write_forbidden"
