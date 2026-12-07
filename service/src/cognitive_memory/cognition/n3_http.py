"""Scoped HTTP adapters for N3 previews. Observation annotations enter via capture."""
import json
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from pydantic import AwareDatetime, Field, StrictBool, model_validator

from cognitive_memory.cognition.ccp_http import (
    CCPBody, ID, Text, Routed, _access, _grant, _read_scope, _reject,
)
from cognitive_memory.cognition.expression_policy import ContentState, presentation
from cognitive_memory.cognition.learning_preview import read_snapshot
from cognitive_memory.cognition.memory_greenlane import compression_preview
from cognitive_memory.cognition.problem_heuristics import analyze_problem
from cognitive_memory.cognition.tip_of_tongue_recall import recall
from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.mcre_sources import scenario_scope, sources_for_bank

_READ = "memory.read"
_ADVICE = {"kind": "hypothesis", "origin_verified": False, "execution_allowed": False,
           "status": "Candidate", "inferred": True, "confidence": None}


class SourceRequest(Routed):
    task_context_id: ID | None = None


class Replacement(CCPBody):
    source_ref: ID
    char_start: int = Field(ge=0, strict=True)
    char_end: int = Field(gt=0, strict=True)
    text: str = Field(min_length=1, max_length=16000)


class GreenlaneIn(SourceRequest):
    source_refs: tuple[ID, ...] = Field(min_length=1, max_length=32)
    char_budget: int = Field(ge=1, le=16000, strict=True)
    replacements: tuple[Replacement, ...] = Field(default=(), max_length=32)


class Cues(CCPBody):
    time_start: AwareDatetime | None = None
    time_end: AwareDatetime | None = None
    scene: ID | None = None
    entities: frozenset[ID] = Field(default=frozenset(), max_length=16)
    roles: frozenset[ID] = Field(default=frozenset(), max_length=16)
    encoding_context: ID | None = None

    @model_validator(mode="after")
    def time_window(self):
        if (self.time_start is None) != (self.time_end is None) or (
            self.time_start is not None and self.time_start >= self.time_end
        ):
            raise ValueError("explicit increasing time window required")
        return self


class RecognitionIn(SourceRequest):
    query: ID
    clues: Cues
    limit: int = Field(default=5, ge=1, le=12, strict=True)


class ProblemNode(CCPBody):
    id: ID
    requires: frozenset[ID] = Field(default=frozenset(), max_length=16)
    cost: int = Field(default=1, ge=0, le=1000, strict=True)
    blocked: StrictBool = False
    framing: Literal["competition", "constraint"] | None = None


class Participant(CCPBody):
    participant: ID
    role: ID
    decision_scope: ID


class AnalogyIn(CCPBody):
    version: ID
    source_refs: tuple[ID, ...] = Field(min_length=1, max_length=16)
    required_structure: frozenset[ID] = Field(min_length=1, max_length=16)
    target_structure: frozenset[ID] = Field(max_length=16)
    causal_preconditions: frozenset[ID] = Field(min_length=1, max_length=16)
    known_failures: frozenset[ID] = Field(default=frozenset(), max_length=16)


class ReframeIn(CCPBody):
    obstacle: ID
    reinterpretation: ID
    perspective: Literal["competition_to_cooperation", "constraint_to_differentiation"]


class ProblemIn(SourceRequest):
    goal: Text
    owner: ID
    role: ID
    situation: Text
    participants: tuple[Participant, ...] = Field(min_length=1, max_length=16)
    nodes: tuple[ProblemNode, ...] = Field(min_length=1, max_length=32)
    current_state: frozenset[ID] = Field(default=frozenset(), max_length=32)
    success_criteria: frozenset[ID] = Field(min_length=1, max_length=16)
    hard_constraints: frozenset[ID] = Field(default=frozenset(), max_length=16)
    authority: frozenset[ID] = Field(default=frozenset(), max_length=32)
    budget: int = Field(ge=0, le=1000, strict=True)
    analogy: AnalogyIn | None = None
    deadlock: StrictBool = False
    reframe: ReframeIn | None = None


def _visible_sources(conn, db, scoped, grant, task_context_id, refs=None):
    """Intersect live MCRE source visibility with the exact N3 capture scope."""
    profile = scoped.scope
    expected = {"subject": profile.subject, "bank_id": profile.bank, "context": dict(profile.context)}
    task_scope = None
    if grant:
        if not task_context_id:
            raise _reject("scenario_scope_denied")
        try:
            task_scope = scenario_scope(db, grant, task_context_id, profile.bank)
        except AgentAccessError as exc:
            raise _reject("scenario_scope_denied") from exc
    grounded = sources_for_bank(conn, profile.bank, scope=task_scope)
    selected = {}
    for ref in (grounded if refs is None else dict.fromkeys(refs)):
        source = grounded.get(ref)
        if source is None:
            continue
        row = conn.execute("SELECT metadata_json FROM observations WHERE id=?", (ref,)).fetchone()
        if row is None:
            continue
        metadata = json.loads(row["metadata_json"])
        identity = metadata.get("identity")
        if (metadata.get("bank_id") != profile.bank or metadata.get("n3_scope") != expected
                or not isinstance(identity, dict) or identity.get("subject_id") != profile.subject):
            continue
        expression = metadata.get("expression", "normal")
        if expression not in ("normal", "on_request", "withhold"):
            continue
        view = presentation(ContentState(ref, "present", None, None, expression),
                            requested=True, authorized=grounded.__contains__, recheck=lambda: True)
        if view and view.render:
            selected[ref] = (source.observation.text, metadata)
            if len(selected) > 256:
                raise _reject("n3_source_budget_exceeded", 409)
    return selected


def register_n3_routes(app: FastAPI, service, pref: str):
    db = service.db
    base = f"{pref}/cognition/n3"

    def context(request, body):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        return scoped, access

    @app.post(f"{base}/greenlane/check")
    def greenlane(body: GreenlaneIn, request: Request):
        scoped, access = context(request, body)
        with read_snapshot(db) as conn:
            grant = _grant(conn, request, access, scoped, _READ)
            sources = _visible_sources(conn, db, scoped, grant, body.task_context_id, body.source_refs)
            if sources.keys() != set(body.source_refs) or any(item.source_ref not in sources for item in body.replacements):
                raise _reject("source_unavailable", 404)
            try:
                preview = compression_preview(sources, body.replacements, char_budget=body.char_budget)
            except ValueError as exc:
                raise _reject(str(exc), 422) from exc
            _grant(conn, request, access, scoped, _READ)
        return jsonable_encoder({"domain": scoped.domain, **preview})

    @app.post(f"{base}/recall/recognition")
    def recognition(body: RecognitionIn, request: Request):
        scoped, access = context(request, body)
        with read_snapshot(db) as conn:
            grant = _grant(conn, request, access, scoped, _READ)
            sources = _visible_sources(conn, db, scoped, grant, body.task_context_id)
            result = recall(sources, query=body.query, clues=body.clues, limit=body.limit)
            _grant(conn, request, access, scoped, _READ)
        return jsonable_encoder({**_ADVICE, "domain": scoped.domain, **result})

    @app.post(f"{base}/problem/heuristics")
    def heuristics(body: ProblemIn, request: Request):
        scoped, access = context(request, body)
        with read_snapshot(db) as conn:
            grant = _grant(conn, request, access, scoped, _READ)
            sources = (_visible_sources(conn, db, scoped, grant, body.task_context_id, body.analogy.source_refs)
                       if body.analogy else {})

            def recheck():
                _grant(conn, request, access, scoped, _READ)
                return True

            try:
                result = analyze_problem(scoped.scope, body, source_visible=sources.__contains__, recheck=recheck)
            except ValueError as exc:
                raise _reject(str(exc), 422) from exc
            recheck()
        return jsonable_encoder({**_ADVICE, "domain": scoped.domain, **result})
