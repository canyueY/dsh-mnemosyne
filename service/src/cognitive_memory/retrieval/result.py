# -*- coding: utf-8 -*-
"""One retrieval result shape for the service and every client."""

from __future__ import annotations

from typing import Any

_USABLE = {"FOUND", "PARTIAL"}


def finalize_retrieval(payload: dict[str, Any] | None) -> dict[str, Any]:
    out = dict(payload or {})
    status = str(out.get("status") or "")
    blocked = status == "CONTEXT_UNAVAILABLE"
    items = out.get("items") if isinstance(out.get("items"), list) else []
    fragments = out.get("fragments") if isinstance(out.get("fragments"), list) else []
    brief = out.get("brief")
    brief = "" if brief is None else str(brief)
    if blocked:
        items = []
        fragments = []
        brief = ""
        out["count"] = 0
        out["token_estimate"] = 0
        out["retrieval_ready"] = False
        out["detail"] = str(out.get("detail") or "budget_insufficient")
        out["context_status"] = str(out.get("context_status") or "unavailable")
    else:
        out["count"] = len(items) if out.get("count") is None else int(out["count"])
        tokens = out.get("token_estimate")
        out["token_estimate"] = 0 if tokens is None else int(tokens)
        if out.get("retrieval_ready") is None:
            out["retrieval_ready"] = status in _USABLE
        else:
            out["retrieval_ready"] = bool(out["retrieval_ready"])
    request = out.get("request") if isinstance(out.get("request"), dict) else {}
    if not out.get("request_id") and request.get("request_id"):
        out["request_id"] = request["request_id"]
    out["status"] = status
    out["items"] = items
    out["fragments"] = fragments
    out["brief"] = brief
    out["context_usable"] = (not blocked) and status in _USABLE and bool(brief)
    return out
