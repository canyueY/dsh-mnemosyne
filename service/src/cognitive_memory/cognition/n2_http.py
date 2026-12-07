# -*- coding: utf-8 -*-
"""N2 read-only HTTP endpoints protected by AccessContext and ProfileScope."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Literal

from fastapi import FastAPI, Request
from pydantic import Field, StrictBool

from cognitive_memory.cognition.attribution_guard import reflect_attribution
from cognitive_memory.cognition.ccp_http import (
    CCPBody,
    ID,
    Routed,
    _access,
    _grant,
    _read_scope,
    _reject,
)
from cognitive_memory.cognition.ccp_store import LIMIT
from cognitive_memory.cognition.emotion_decoder import decode_emotion_message
from cognitive_memory.cognition.learning_preview import read_snapshot
from cognitive_memory.cognition.perspective_projection import (
    MeaningRule,
    Position,
    build_three_perspective_clarification,
)

_READ = "memory.read"


class PositionIn(CCPBody):
    ref: ID
    actor: ID
    role: Literal["user", "agent", "external"]
    meaning: str = Field(min_length=1, max_length=512)
    supports: StrictBool = True
    source_refs: tuple[ID, ...] = Field(min_length=1, max_length=16)
    agreement: ID | None = None
    revision: int = Field(default=1, ge=1, strict=True)
    supersedes: ID | None = None


class MeaningRuleIn(CCPBody):
    ref: ID
    utterance: str = Field(min_length=1, max_length=256)
    source_perspective: ID
    target_perspective: ID
    meaning: str = Field(min_length=1, max_length=512)
    context: dict[str, str] = Field(default_factory=dict)
    source_refs: tuple[ID, ...] = Field(min_length=1, max_length=16)


class PerspectiveCompareIn(Routed):
    topic: str = Field(min_length=1, max_length=256)
    agent: ID
    positions: tuple[PositionIn, ...] = Field(min_length=1, max_length=64)
    utterance: str | None = Field(default=None, max_length=256)
    meaning_rules: tuple[MeaningRuleIn, ...] = Field(default=(), max_length=32)
    source_perspective: ID = "user"
    target_perspective: ID = "agent"
    context: dict[str, str] = Field(default_factory=dict)
    revoked_source_refs: tuple[ID, ...] = Field(default=(), max_length=64)


class EmotionDecodeIn(Routed):
    text: str = Field(min_length=1, max_length=4000)
    behaviors: list[str] = Field(default_factory=list, max_length=32)
    has_individual_pattern: StrictBool = False
    pattern_match: float | None = Field(default=None, ge=0.0, le=1.0, allow_inf_nan=False)
    system_metrics: dict[str, Any] | None = None
    user_correction: dict[str, Any] | None = None
    previous_hypothesis_id: ID | None = None
    requested_detail: StrictBool = False


class AttributionReflectIn(Routed):
    statement: str = Field(min_length=1, max_length=4000)
    shared_goal: str = Field(default="", max_length=512)
    known_efforts: list[str] = Field(default_factory=list, max_length=16)
    controllable_variables: list[str] = Field(default_factory=list, max_length=16)
    uncontrollable_variables: list[str] = Field(default_factory=list, max_length=16)
    participants: list[str] = Field(default_factory=list, max_length=16)


def _db_revoked_sources(conn, bank: str) -> set[str]:
    revoked: set[str] = set()
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='source_revision_tombstones'").fetchone():
        for row in conn.execute("SELECT root_source_id FROM source_revision_tombstones WHERE bank_id=?", (bank,)):
            revoked.add(str(row[0]))
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='evidences'").fetchone():
        for row in conn.execute(
            "SELECT id, root_source_id FROM evidences WHERE bank_id=? AND validation_state='revoked'",
            (bank,),
        ):
            revoked.add(str(row[0]))
            if row[1]:
                revoked.add(str(row[1]))
    return revoked


def register_n2_routes(app: FastAPI, service, pref: str) -> None:
    db = service.db
    base = f"{pref}/cognition/n2"

    @app.post(f"{base}/perspective/compare")
    def perspective_compare(body: PerspectiveCompareIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        with read_snapshot(db) as conn:
            def recheck() -> bool:
                _grant(conn, request, access, scoped, _READ)
                return True

            recheck()
            revoked = _db_revoked_sources(conn, scoped.scope.bank) | set(body.revoked_source_refs)
            positions = tuple(
                Position(
                    scope=scoped.scope,
                    ref=p.ref,
                    topic=body.topic,
                    actor=p.actor,
                    role=p.role,
                    meaning=p.meaning,
                    supports=p.supports,
                    source_refs=p.source_refs,
                    agreement=p.agreement,
                    revision=p.revision,
                    supersedes=p.supersedes,
                )
                for p in body.positions
            )
            rules = tuple(
                MeaningRule(
                    scope=scoped.scope,
                    ref=r.ref,
                    utterance=r.utterance,
                    source_perspective=r.source_perspective,
                    target_perspective=r.target_perspective,
                    meaning=r.meaning,
                    context=tuple(sorted(r.context.items())),
                    source_refs=r.source_refs,
                )
                for r in body.meaning_rules
            )
            try:
                result = build_three_perspective_clarification(
                    positions,
                    scope=scoped.scope,
                    topic=body.topic,
                    agent=body.agent,
                    visible=lambda _: True,
                    recheck=recheck,
                    scan_limit=LIMIT,
                    source_visible=lambda ref: ref not in revoked,
                    revision_links={},
                    utterance=body.utterance,
                    meaning_rules=rules,
                    source_perspective=body.source_perspective,
                    target_perspective=body.target_perspective,
                    context=body.context,
                )
            except ValueError as exc:
                raise _reject(str(exc), 422) from exc
            if result is None:
                raise _reject("perspective_projection_unavailable", 409)
            recheck()

        sv = result.shared_view
        return {
            "ok": True,
            "kind": result.kind,
            "status": "Candidate",
            "origin_verified": result.origin_verified,
            "claim_confidence_delta": result.claim_confidence_delta,
            "execution_allowed": False,
            "domain": scoped.domain,
            "topic": result.topic,
            "never_assume_same_meaning": result.never_assume_same_meaning,
            "shared_view": {
                "user_beliefs": [asdict(p) for p in sv.user_beliefs],
                "agent_assessments": [asdict(p) for p in sv.agent_assessments],
                "external_evidence": [asdict(p) for p in sv.external_evidence],
                "shared_understanding": [list(x) for x in sv.shared_understanding],
                "unresolved_meanings": list(sv.unresolved_meanings),
                "superseded_refs": list(sv.superseded_refs),
            },
            "lenses": result.lenses,
            "clarification_questions": list(result.clarification_questions),
            "translation_options": (
                {
                    "original": result.translation_options.original,
                    "source_perspective": result.translation_options.source_perspective,
                    "target_perspective": result.translation_options.target_perspective,
                    "status": result.translation_options.status,
                    "candidates": [asdict(c) for c in result.translation_options.candidates],
                }
                if result.translation_options
                else None
            ),
        }

    @app.post(f"{base}/emotion/decode")
    def emotion_decode(body: EmotionDecodeIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        with read_snapshot(db) as conn:
            _grant(conn, request, access, scoped, _READ)
            result = decode_emotion_message(
                body.text,
                domain=scoped.domain,
                behaviors=body.behaviors,
                has_individual_pattern=body.has_individual_pattern,
                pattern_match=body.pattern_match,
                system_metrics=body.system_metrics,
                user_correction=body.user_correction,
                previous_hypothesis_id=body.previous_hypothesis_id,
                requested_detail=body.requested_detail,
            )
            _grant(conn, request, access, scoped, _READ)
        return result

    @app.post(f"{base}/attribution/reflect")
    def attribution_reflect(body: AttributionReflectIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        with read_snapshot(db) as conn:
            _grant(conn, request, access, scoped, _READ)
            result = reflect_attribution(
                body.statement,
                domain=scoped.domain,
                shared_goal=body.shared_goal,
                known_efforts=body.known_efforts,
                controllable_variables=body.controllable_variables,
                uncontrollable_variables=body.uncontrollable_variables,
                participants=body.participants,
            )
            _grant(conn, request, access, scoped, _READ)
        return result
