"""Five-stage perception runs.

External vision and network calls stay behind an explicit provider. Without one,
media input is unavailable rather than described. Generated completions stay
hypotheses and are not evidence.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

STAGES = ("parse", "group", "direct_evidence", "prior_context", "output")
_AFTER_PARSE = ("group", "direct_evidence", "prior_context", "output")
_PATCH_DEFAULT = ("group", "prior_context", "output")


def _now(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def schema_match(text: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Text similarity alone is not a schema match."""
    return {
        "match": "no_match" if not schema else "partial",
        "text_similarity_is_match": False,
        "schema_id": None if not schema else schema.get("id"),
        "text_kept": text,
    }


def _span(text: str, start: int, end: int) -> dict[str, Any]:
    return {"kind": "text", "start": start, "end": end, "text": text[start:end]}


def perceive(payload: dict[str, Any] | None, *, provider: Any = None, external_provider: Any = None, now: datetime | None = None) -> dict[str, Any]:
    """Run the five stages. ``completed`` does not mean the result is Verified."""
    body = dict(payload or {})
    text = str(body.get("text") or "")
    media = [str(item) for item in (body.get("media_refs") or [])]
    moment = _now(now)
    provider_mode = "unused"
    visual: list[dict[str, Any]] = []
    if media:
        if provider is None:
            provider_mode = "unavailable"
        else:
            produced = provider(body)
            provider_mode = str((produced or {}).get("mode") or "mock")
            if provider_mode not in {"real", "mock"}:
                provider_mode = "mock"
            visual = list((produced or {}).get("items") or [])
    stages = _stages(text, media, visual, body, provider_mode)
    context = stages[3]
    if context["status"] == "requested":
        if external_provider is None:
            context.update(status="unavailable", reason="external_provider_required", source_refs=[])
        else:
            fetched = external_provider(body)
            sources = list((fetched or {}).get("source_refs") or [])
            context.update(status="used" if sources else "unavailable", source_refs=sources,
                           reason=None if sources else "external_sources_missing")
    hypotheses = _hypotheses(text, body)
    status = "completed"
    if media and provider_mode != "real":
        status = "partial" if text else "failed"
    if body.get("unknown"):
        status = "partial"
    return {
        "run_id": str(body.get("run_id") or uuid4()),
        "status": status,
        "verified": False,
        "provider_mode": provider_mode,
        "automatic_perception": False,
        "source_text": text,
        "media_refs": media,
        "stages": stages,
        "hypotheses": hypotheses,
        "parent_run_id": body.get("parent_run_id"),
        "created_at": moment.isoformat(),
    }


def correct(run: dict[str, Any], patch: dict[str, Any], *, provider: Any = None, now: datetime | None = None) -> dict[str, Any]:
    """Recalculate from parse on a parse error, otherwise from grouping. The old run is superseded."""
    previous = dict(run)
    previous["status"] = "superseded"
    parse_error = bool(patch.get("parse_error"))
    rerun = list(STAGES if parse_error else _PATCH_DEFAULT)
    payload = {
        "text": patch.get("text", run.get("source_text") or ""),
        "media_refs": patch.get("media_refs", run.get("media_refs") or []),
        "slots": patch.get("slots", []),
        "evidence_refs": patch.get("evidence_refs", []),
        "alternatives": patch.get("alternatives", []),
        "allow_external": patch.get("allow_external", False),
        "budget": patch.get("budget", 0),
        "sequence": patch.get("sequence", []),
        "repeats": patch.get("repeats", {}),
        "low_information": patch.get("low_information", []),
        "parent_run_id": run.get("run_id"),
        "unknown": patch.get("unknown", False),
    }
    nxt = perceive(payload, provider=provider, now=now)
    nxt["rerun_stages"] = rerun
    nxt["patch_ref"] = patch.get("patch_id")
    return {"previous": previous, "run": nxt}


def explanation_lock(
    run: dict[str, Any],
    *,
    expires_at: datetime,
    now: datetime | None = None,
    counterevidence: list[str] | None = None,
    revoked: bool = False,
    run_version: int | None = None,
    expected_version: int | None = None,
) -> dict[str, Any]:
    """A short explanation hold. It is not an authorization or database lock."""
    moment = _now(now)
    deadline = _now(expires_at)
    reason = None
    if revoked:
        reason = "revoked"
    elif counterevidence:
        reason = "counterevidence"
    elif run_version is not None and expected_version is not None and run_version != expected_version:
        reason = "version"
    elif moment >= deadline:
        reason = "expired"
    return {
        "run_id": run.get("run_id"),
        "kind": "explanation",
        "authorization": False,
        "expires_at": deadline.isoformat(),
        "broken": reason is not None,
        "reason": reason,
    }


def _stages(text: str, media: list[str], visual: list[dict[str, Any]], body: dict[str, Any], provider_mode: str) -> list[dict[str, Any]]:
    facts = [part for part in text.split("。") if part.strip()]
    allow_external = bool(body.get("allow_external")) and int(body.get("budget") or 0) > 0
    evidence_refs = [str(item) for item in (body.get("evidence_refs") or [])]
    alternatives = list(body.get("alternatives") or [])
    parse_spans = []
    cursor = 0
    for fact in facts:
        start = text.find(fact, cursor)
        end = start + len(fact)
        parse_spans.append(_span(text, start, end))
        cursor = end
    repeats = dict(body.get("repeats") or {})
    low_information = {str(item) for item in (body.get("low_information") or [])}
    groups = [{"id": f"text-{index}", "kind": "text", "priority": 1.0, "source_refs": [span]} for index, span in enumerate(parse_spans)]
    for index, ref in enumerate(media):
        priority = 1.0
        if int(repeats.get(ref) or 1) > 1:
            priority *= 0.5
        if ref in low_information:
            priority *= 0.5
        groups.append({
            "id": f"visual-{index}",
            "kind": "visual",
            "priority": priority,
            "source_refs": [ref],
            "provider_mode": provider_mode,
        })
    direct = "matched" if evidence_refs and not alternatives else "no_match"
    if alternatives:
        direct = "ambiguous"
    elif not evidence_refs:
        direct = "no_match"
    prior_status = "requested" if allow_external else "skipped"
    return [
        {"stage": "parse", "status": "completed", "locators": parse_spans, "source_text": text},
        {"stage": "group", "status": "completed", "clusters": groups},
        {
            "stage": "direct_evidence",
            "status": "completed",
            "match": direct,
            "evidence_refs": evidence_refs,
            "alternatives": alternatives,
            "schema_required": False,
        },
        {
            "stage": "prior_context",
            "status": prior_status,
            "reason": None if allow_external else "authorization_or_budget",
        },
        {
            "stage": "output",
            "status": "completed",
            "kept_text": [span["text"] for span in parse_spans],
            "visual_items": visual,
        },
    ]


def _hypotheses(text: str, body: dict[str, Any]) -> list[dict[str, Any]]:
    slots = list(body.get("slots") or [])
    missing = [slot for slot in slots if slot.get("value") in (None, "")]
    sequence = list(body.get("sequence") or [])
    gaps = [index for index, item in enumerate(sequence) if item in (None, "")]
    if not missing and not gaps:
        return []
    return [
        {
            "inferred": True,
            "evidence": False,
            "missing_slots": [slot.get("name") for slot in missing],
            "sequence_gaps": gaps,
            "source_text": text,
            "source_sequence": sequence,
            "unknown": bool(body.get("unknown")) or bool(gaps),
        }
    ]
