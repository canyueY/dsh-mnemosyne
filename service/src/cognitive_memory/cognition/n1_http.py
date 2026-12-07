"""N1 projections over authorized CCP observations and inert WP07 procedures."""
from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import Field, StrictBool

from cognitive_memory.cognition.affordance_projection import UseOccurrence, induce_affordances
from cognitive_memory.cognition.ccp_http import (
    CCPBody, Health, ID, Routed, _access, _grant, _now, _payload, _present, _read_scope, _reject, _scoped_snapshot,
    _superseded,
)
from cognitive_memory.cognition.ccp_store import LIMIT
from cognitive_memory.cognition.fast_slow_router import FAMILIAR_AT, FAST_OPERATION, ReviewState, route_system
from cognitive_memory.cognition.learning_preview import read_snapshot
from cognitive_memory.cognition.need_urgency import CRITICAL_AT, NeedSignal, rank_needs
from cognitive_memory.governance.write_permits import PermitError
from cognitive_memory.strategy.policy_compiler import procedure_for
from cognitive_memory.strategy.policy_deployment import decode

_READ = "memory.read"
_DOMAINS = {"WCD", "PCD"}
_ADVICE = {"kind": "hypothesis", "status": "Candidate", "confidence": None, "inferred": True,
           "origin_verified": False, "execution_allowed": False}


class NeedIn(CCPBody):
    need: ID
    state_gap: Health
    context_urgency: Health
    long_term_goal_weight: Health
    satisfaction_trend: Annotated[float, Field(ge=-1, le=1, allow_inf_nan=False)]


class NeedsIn(Routed):
    needs: tuple[NeedIn, ...] = Field(min_length=1, max_length=16)


class AffordancesIn(Routed):
    action: ID
    outcome: ID
    min_roots: int = Field(default=2, ge=2, le=LIMIT, strict=True)


class SystemIn(Routed):
    operation: ID
    target_domain: Literal["WCD", "PCD"] | None = None
    risk: Literal["low", "high", "unknown"] = "unknown"
    familiarity: Health = 0
    review: ReviewState = "unknown"
    habitual_review: StrictBool = False
    procedure_ref: ID | None = None


def _origin(snapshot, ref):
    """Derived copies of an observation never become independent roots."""
    pending, seen, roots = [ref], set(), set()
    while pending:
        item = pending.pop()
        if item in seen:
            continue
        seen.add(item)
        parents = snapshot.parents[item]
        if parents:
            pending.extend(parent for parent in parents if parent in snapshot.rows)
        else:
            roots.add(snapshot.rows[item]["source_id"])
    return next(iter(roots)) if len(roots) == 1 else None


def _use_projection(snapshot, body, recheck):
    scope = snapshot.scope.scope
    now, superseded = _now(), _superseded(snapshot)
    occurrences, visible_refs, withdrawn_origins = [], set(), set()
    for ref, row in snapshot.rows.items():
        if row["source_withdrawn"] or not row["source_present"]:
            withdrawn_origins.add(row["source_id"])
        use = _payload(row).get("observed_use") if row["kind"] == "expression" else None
        if not use or (use["action"], use["outcome"]) != (body.action, body.outcome):
            continue
        if not snapshot.is_live(ref):
            continue
        origin = _origin(snapshot, use["evidence_ref"])
        if origin is None:
            continue
        view = _present(snapshot, ref, requested=True, at=now, superseded=superseded)
        if view and view.render:
            visible_refs.add(ref)
        occurrences.append(UseOccurrence(scope, ref, origin, use["object_id"], use["action"], use["outcome"],
                                         True, use["supports"]))

    # A still-live restricted counterexample cannot turn into positive evidence by hiding it.
    restricted_counters = {item.object_id for item in occurrences if not item.supports and item.ref not in visible_refs}
    return induce_affordances(
        occurrences, scope=scope, min_roots=body.min_roots, scan_limit=LIMIT,
        visible=lambda item: item.ref in visible_refs and item.object_id not in restricted_counters,
        recheck=recheck, withdrawn_origins=frozenset(withdrawn_origins),
    )


def _procedure(conn, scoped, body, recheck, grant):
    if not body.procedure_ref or body.operation != FAST_OPERATION or scoped.domain != "WCD":
        return None
    row = conn.execute("SELECT * FROM cognition_runs WHERE id=? AND bank_id=?",
                       (body.procedure_ref, scoped.scope.bank)).fetchone()
    try:
        _, artifact = decode(row, body.procedure_ref)
    except PermitError:
        return None
    ir = artifact.body.ir
    # Verification checks the exact registered descriptor. Only inert plans
    # without effects or unresolved runtime preconditions qualify as Fast.
    if ir.kind != "procedure" or ir.scope() != scoped.scope or ir.effect_manifest or not ir.steps:
        return None
    proc = procedure_for(ir, grant.revision if grant else 0)
    return proc.plan(proc.key, _now(), frozenset(), recheck)


def register_n1_routes(app: FastAPI, service, pref: str):
    db = service.db
    base = f"{pref}/cognition/n1"

    @app.post(f"{base}/need-urgency")
    def need_urgency(body: NeedsIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        with read_snapshot(db) as conn:
            _grant(conn, request, access, scoped, _READ)
            try:
                priorities = rank_needs(scoped.domain, tuple(NeedSignal(**item.model_dump()) for item in body.needs))
            except ValueError as exc:
                raise _reject(str(exc), 422) from exc
            _grant(conn, request, access, scoped, _READ)
        return {**_ADVICE, "domain": scoped.domain, "critical_at": CRITICAL_AT,
                "priorities": [asdict(item) for item in priorities]}

    @app.post(f"{base}/affordances/project")
    def affordances(body: AffordancesIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        _read_scope(scoped)
        with read_snapshot(db) as conn:
            def recheck():
                _grant(conn, request, access, scoped, _READ)
                return True

            recheck()
            snapshot = _scoped_snapshot(conn, scoped)
            result = _use_projection(snapshot, body, recheck)
            if result is None:
                raise _reject("projection_unavailable", 409)
            items = [{
                **_ADVICE, "kind": item.kind, "object_id": item.object_id, "action": item.action,
                "outcome": item.outcome, "independent_roots": len(item.support_roots),
                "counter_roots": len(item.counter_roots),
                "source_refs": sorted({snapshot.rows[ref]["source_id"] for ref in item.source_refs}
                                      | item.support_roots | item.counter_roots),
                "record_refs": item.source_refs,
                "citations": [
                    {"record_ref": ref, "source_ref": snapshot.rows[ref]["source_id"],
                     "quote": _payload(snapshot.rows[ref])["text"][:240]}
                    for ref in item.source_refs
                ],
            } for item in result]
        return {**_ADVICE, "domain": scoped.domain, "affordances": items}

    @app.post(f"{base}/dual-system/route")
    def dual_system(body: SystemIn, request: Request):
        scoped = body.projection()
        access = _access(request, scoped, _READ)
        # Mixed intents may only receive an inert Slow decision, using the
        # original explicit scope for authorization and opening no projection.
        anchor = body if scoped.domain in _DOMAINS else Routed(scope=body.scope)
        anchor_scope = anchor.projection()
        cross = scoped.domain not in _DOMAINS or body.target_domain not in {None, scoped.domain}
        with read_snapshot(db) as conn:
            grant = _grant(conn, request, access, anchor_scope, _READ)

            def recheck():
                _grant(conn, request, access, anchor_scope, _READ)
                return True

            review = body.review
            plan = None
            if (not cross and body.operation == FAST_OPERATION and review == "clear" and body.risk == "low"
                    and body.familiarity >= FAMILIAR_AT and not body.habitual_review):
                _read_scope(scoped)
                try:
                    snapshot = _scoped_snapshot(conn, scoped)
                except HTTPException as exc:
                    if exc.status_code != 409:
                        raise
                    review = "unknown"
                else:
                    if any(row["kind"] == "handoff" and snapshot.is_live(ref) and _payload(row)["unverified_items"]
                           for ref, row in snapshot.rows.items()):
                        review = "NeedsReview"
                if review == "clear":
                    plan = _procedure(conn, scoped, body, recheck, grant)
            advice = route_system(domain=scoped.domain, cross_domain=cross, operation=body.operation,
                                  risk=body.risk, familiarity=body.familiarity, review=review,
                                  procedure_available=bool(plan), habitual_review=body.habitual_review)
            recheck()
        return {**_ADVICE, **asdict(advice), "domain": scoped.domain,
                "procedure_steps": plan if advice.route == "Fast" else None}
