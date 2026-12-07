"""Explicitly scoped CCP request handlers. General memory and Permit APIs are unchanged."""
from __future__ import annotations

import json
import secrets
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StringConstraints

from cognitive_memory.cognition.capability_trajectory import Attempt, TaskConditions, conditional_trajectory
from cognitive_memory.cognition.ccp_store import LIMIT, ProjectionScope, ProjectionSnapshot, record_projection
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord, project_preference
from cognitive_memory.cognition.cross_domain_gate import evaluate_gate
from cognitive_memory.cognition.domain_router import Domain, route_domain
from cognitive_memory.cognition.expression_policy import ContentState, Presentation, presentation
from cognitive_memory.cognition.narrative_projection import NarrativeEpisode, project_narrative
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.governance import http_write_permits
from cognitive_memory.governance.access import resolve_access
from cognitive_memory.identity.grants import audit, hash_token, read_grant_on_connection

ID = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Expression = Literal["normal", "on_request", "withhold"]
Health = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
_READ, _WRITE = "memory.read", "memory.write"


class CCPBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ScopeInput(CCPBody):
    subject: ID
    bank_id: ID
    context: dict[ID, ID] = Field(min_length=1, max_length=12)

    def profile(self):
        return ProfileScope(self.subject, self.bank_id, tuple(self.context.items()))


class Routed(CCPBody):
    scope: ScopeInput
    task_id: ID | None = None
    scene: ID | None = None
    intent: ID | None = None

    def projection(self):
        scope = self.scope.profile()
        return ProjectionScope(scope, route_domain(
            scope, bank_id=self.scope.bank_id, task_id=self.task_id, scene=self.scene, intent=self.intent,
        ))


class Conditions(CCPBody):
    task_family: ID
    strategy: ID
    tool_version: ID
    assistance: ID
    evaluation_version: ID

    def bind(self, scope):
        return TaskConditions(scope, **self.model_dump())


class RouteIn(Routed):
    operation: Literal["read", "write"] = "read"
    kind: ID = "expression"
    target_domain: Domain | None = None
    source: Routed | None = None
    shared: bool = False
    conditions: Conditions | None = None


class ProjectPreferenceIn(Routed):
    topic: ID


class RecordIn(Routed):
    event_id: ID
    expression: Expression = "normal"
    confidence: Health | None = None
    access_score: Health | None = None
    dependencies: list[ID] = Field(default_factory=list, max_length=8)


class PreferenceIn(RecordIn):
    topic: ID
    value: Text
    replaces: ID | None = None
    valid_until: AwareDatetime | None = None


class ObservedUse(CCPBody):
    """Structured annotation of what occurred, anchored to an existing scoped observation."""
    evidence_ref: ID
    object_id: ID
    action: ID
    outcome: ID
    supports: StrictBool


class ExpressionIn(RecordIn):
    text: Text
    dependencies: list[ID] = Field(min_length=1, max_length=8)
    observed_use: ObservedUse | None = None


class FilterIn(Routed):
    refs: list[ID] = Field(min_length=1, max_length=32)
    requested: bool = False
    source: Routed | None = None
    shared: bool = False


class WithdrawIn(Routed):
    ref: ID


class AttemptIn(RecordIn):
    conditions: Conditions
    outcome: Literal["success", "failure", "blocked", "unknown"]
    observed_at: AwareDatetime
    blockers: list[ID] = Field(default_factory=list, max_length=16)


class HandoffIn(RecordIn):
    conditions: Conditions
    artifact_version: ID
    decisions: list[Text] = Field(min_length=1, max_length=24)
    unverified_items: list[Text] = Field(default_factory=list, max_length=24)
    permit_ref: ID | None = None


class HandoffProjectIn(Routed):
    conditions: Conditions
    ref: ID


def _reject(code, status=403):
    return HTTPException(status_code=status, detail={"code": code})


def _access(request, scope, permission):
    return resolve_access(request, permission=permission, bank=scope.scope.bank, resource="cognition.ccp")


def _grant(conn, request, access, scope, permission):
    if access.is_node_admin:
        return None
    grant = read_grant_on_connection(conn, access.grant_id)
    token = request.headers.get("x-agent-token", "").strip()
    if (not grant or not grant.is_active() or grant.agent_id != access.actor_id
            or permission not in grant.permissions or scope.scope.bank not in grant.banks
            or not token or not secrets.compare_digest(grant.token_hash, hash_token(token))):
        raise _reject("scope_denied")
    expected = {"subject": scope.scope.subject, "bank_id": scope.scope.bank, "context": dict(scope.scope.context)}
    entries = grant.consent.get("ccp_scopes")
    if (grant.consent.get("user_consent") is not True or not isinstance(entries, list)
            or not any(isinstance(entry, dict) and all(entry.get(k) == v for k, v in expected.items())
                       and isinstance(entry.get("domains"), list) and scope.domain in entry["domains"]
                       for entry in entries)):
        raise _reject("scope_denied")
    return grant


def _gate(scope, *, operation, kind, conditions=None, source=None):
    gate = evaluate_gate(source=source or scope.domain, target=scope.domain, operation=operation,
                         scope=scope.scope, kind=kind, authorized=True, conditions=conditions)
    if not gate.allowed:
        raise _reject(gate.code)


def _read_scope(projection, domain=None):
    _gate(projection, operation="read", kind="expression")
    if domain and projection.domain != domain:
        raise _reject("domain_mismatch")


def _now():
    return datetime.now(timezone.utc)


def _time(value):
    if value is None:
        return None
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def _payload(row):
    return json.loads(row["payload_json"])


def _scope_hash(projection):
    encoded = json.dumps(projection.key, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


def _superseded(snapshot):
    # A later withdrawal of the correction does not resurrect its predecessor.
    return frozenset(data["replaces"] for row in snapshot.rows.values()
                     if row["kind"] == "preference" and (data := _payload(row)).get("replaces"))


def _present(snapshot, ref, *, requested, at, superseded):
    row = snapshot.rows.get(ref)
    if row is None:
        return None
    payload = _payload(row)
    expires = _time(payload.get("valid_until"))
    live = snapshot.is_live(ref)
    active = live and ref not in superseded and (expires is None or at < expires)
    parents = list(snapshot.parents[ref])
    seen = set()
    while active and parents:
        parent = parents.pop()
        if parent in seen:
            continue
        seen.add(parent)
        parent_data = _payload(snapshot.rows[parent])
        expiry = _time(parent_data.get("valid_until"))
        active = (parent not in superseded and (expiry is None or at < expiry)
                  and (parent_data["expression"] == "normal" or
                       parent_data["expression"] == "on_request" and requested))
        parents.extend(snapshot.parents[parent])
    existence = "deleted" if not row["source_present"] else "present" if live else "withdrawn"
    state = ContentState(ref, existence,
                         payload.get("confidence") if active else None,
                         payload.get("access_score") if active else None, payload["expression"])
    view = presentation(state, requested=requested, authorized=snapshot.rows.__contains__, recheck=lambda: True)
    return Presentation(state, active and view.render) if view else None


def _scoped_snapshot(conn, scope):
    try:
        return ProjectionSnapshot(conn, scope)
    except ValueError as exc:
        raise _reject(str(exc), 409) from exc


def _task(body, scope):
    if scope.domain != "WCD" or not body.task_id:
        raise _reject("work_task_required")
    return body.conditions.bind(scope.scope)


def _coverage(service, request, access, scope, task_id, permit_ref):
    if not permit_ref:
        return None
    if not access.is_node_admin and (
        request.headers.get("x-permit-agent-id"), request.headers.get("x-permit-grant-id"),
    ) != (access.actor_id, access.grant_id):
        raise _reject("permit_grant_mismatch")
    result = http_write_permits.read(service, request, permit_ref)
    receipt = result.get("receipt")
    if not receipt or (receipt["bank_id"], receipt["round_id"]) != (scope.scope.bank, task_id):
        raise _reject("permit_not_bound_to_task")
    return {key: receipt[key] for key in ("permit_id", "operation", "bank_id", "round_id", "consumed_at")} | {
        "receipt_sha256": result["receipt_sha256"],
        "status": "committed",
    }


def register_ccp_routes(app: FastAPI, service, pref: str) -> None:
    db = service.db
    base = f"{pref}/cognition"

    @app.post(f"{base}/ccp/route")
    def route(body: RouteIn, request: Request):
        scope = body.projection()
        source = body.source.projection() if body.source else scope
        target = body.target_domain or scope.domain
        permission = _WRITE if body.operation == "write" else _READ
        access = _access(request, scope, permission)
        with db.exclusive() as conn:
            grant = _grant(conn, request, access, scope, permission)
            if source != scope:
                _grant(conn, request, access, source, _READ)
            shared = bool(body.shared and grant and "ccp.shared.read" in grant.permissions)
            gate = evaluate_gate(
                source=source.domain, target=target, operation=body.operation, kind=body.kind,
                scope=scope.scope, authorized=source.scope.subject == scope.scope.subject,
                conditions=body.conditions.bind(scope.scope) if body.conditions else None,
                shared_authorized=shared,
            )
            if gate.allowed and (target != scope.domain or (source != scope and source.domain == scope.domain)):
                raise _reject("scope_mismatch")
        return {"domain": scope.domain, "source_domain": source.domain, "target_domain": target, "gate": asdict(gate)}

    def store(body, request, *, kind):
        scope = body.projection()
        access = _access(request, scope, _WRITE)
        conditions = _task(body, scope) if kind in {"attempt", "handoff"} else None
        _gate(scope, operation="write", kind=kind, conditions=conditions)
        excluded = {"scope", "scene", "intent", "event_id", "dependencies"}
        if isinstance(body, ExpressionIn) and body.observed_use is None:
            excluded.add("observed_use")  # Preserve replay identity for historical records.
        payload = body.model_dump(mode="json", exclude=excluded)
        deps = tuple(dict.fromkeys(body.dependencies))
        with db.transaction() as conn:
            grant = _grant(conn, request, access, scope, _WRITE)
            snapshot = _scoped_snapshot(conn, scope)
            now = _now()
            if isinstance(body, ExpressionIn) and body.observed_use and (
                body.observed_use.evidence_ref not in deps or scope.domain not in {"WCD", "PCD"}
            ):
                raise _reject("observed_use_dependency_required", 422)
            if kind == "preference":
                predecessor = snapshot.rows.get(body.replaces)
                if body.replaces and (
                    predecessor is None or predecessor["kind"] != "preference"
                    or _payload(predecessor)["topic"] != body.topic
                    or not snapshot.is_live(body.replaces)
                ):
                    raise _reject("replacement_unavailable", 409)
                if body.replaces and body.replaces in _superseded(snapshot) and not any(
                    row["actor_id"] == access.actor_id and row["event_id"] == body.event_id
                    for row in snapshot.rows.values()
                ):
                    raise _reject("replacement_conflict", 409)
                if body.valid_until and body.valid_until <= now:
                    raise _reject("invalid_expiry", 422)
            if kind == "attempt" and body.observed_at > now:
                raise _reject("invalid_observed_at", 422)
            if kind == "handoff" and body.permit_ref:
                _coverage(service, request, access, scope, body.task_id, body.permit_ref)
            try:
                ref, origin = record_projection(service, conn, snapshot=snapshot, access=access, grant=grant,
                                                event_id=body.event_id, kind=kind, payload=payload, recorded_at=now,
                                                dependencies=deps)
            except ValueError as exc:
                raise _reject(str(exc), 409) from exc
            _grant(conn, request, access, scope, _WRITE)
        return {"ref": ref, "source_ref": origin, "domain": scope.domain}

    @app.post(f"{base}/preferences")
    def preference(body: PreferenceIn, request: Request):
        _read_scope(body.projection(), "PCD")
        return store(body, request, kind="preference")

    @app.post(f"{base}/preferences/project")
    def preferences(body: ProjectPreferenceIn, request: Request):
        scope = body.projection()
        access = _access(request, scope, _READ)
        _read_scope(scope, "PCD")
        with db.exclusive() as conn:
            _grant(conn, request, access, scope, _READ)
            snapshot = _scoped_snapshot(conn, scope)
            now = _now()
            # Supersession remains effective after the correction stops rendering.
            rows = [row for row in snapshot.rows.values() if row["kind"] == "preference"
                    and _payload(row)["topic"] == body.topic]
            hidden = set()
            for row in rows:
                view = _present(snapshot, row["id"], requested=True, at=now, superseded=frozenset())
                if not view or not view.render:
                    hidden.add(row["id"])
            records = [PreferenceRecord(
                row["id"], row["source_id"], scope.scope, data["topic"], data["value"],
                "user_statement", True, _time(row["recorded_at"]), _time(data["valid_until"]), data["replaces"],
            ) for row in rows if (data := _payload(row))]
            view = project_preference(
                records, scope=scope.scope, topic=body.topic, as_of=now, enabled=True,
                min_roots=2, scan_limit=LIMIT, visible=lambda row: row.ref not in hidden,
                withdrawn=frozenset(hidden), superseded_refs=_superseded(snapshot),
                recheck=lambda: _grant(conn, request, access, scope, _READ) is not None or access.is_node_admin,
            )
            record_refs = sorted({ref for item in view.evidence for ref in item.source_refs}) if view else []
            return {"domain": "PCD", "status": view.status if view else "unknown",
                    "value": view.value if view else None, "record_refs": record_refs,
                    "source_refs": [snapshot.rows[ref]["source_id"] for ref in record_refs]}

    @app.post(f"{base}/expression")
    def expression(body: ExpressionIn, request: Request):
        return store(body, request, kind="expression")

    @app.post(f"{base}/expression/filter")
    def filter_expression(body: FilterIn, request: Request):
        target = body.projection()
        source = body.source.projection() if body.source else target
        access = _access(request, target, _READ)
        cross = source.domain != target.domain or source.domain == "shared"
        if source.scope.subject != target.scope.subject or (source != target and not cross):
            raise _reject("scope_mismatch")
        if cross and not body.shared:
            raise _reject("shared_authorization_required")
        with (db.transaction() if cross else db.exclusive()) as conn:
            target_grant = _grant(conn, request, access, target, _READ)
            _grant(conn, request, access, source, _READ)
            shared = bool(body.shared and target_grant and "ccp.shared.read" in target_grant.permissions)
            if cross and not shared:
                raise _reject("shared_authorization_required")
            if not cross:
                _read_scope(target)
            snapshot = _scoped_snapshot(conn, source)
            now, superseded = _now(), _superseded(snapshot)
            items = []
            for ref in dict.fromkeys(body.refs):
                view = _present(snapshot, ref, requested=body.requested, at=now, superseded=superseded)
                if view is None or (cross and not view.render):
                    continue
                data = _payload(snapshot.rows[ref])
                item = asdict(view)
                item["authorized"] = True
                if view.render:
                    # Only the presentation text crosses this boundary; internal conditions and Permit bindings do not.
                    item["content"] = data.get("text", data.get("value", data.get("decisions", data.get("outcome"))))
                items.append(item)
            _grant(conn, request, access, source, _READ)
            _grant(conn, request, access, target, _READ)
            gate = evaluate_gate(
                source=source.domain, target=target.domain, operation="read", kind="expression",
                scope=target.scope, authorized=True, shared_authorized=shared,
                audit_shared_read=lambda: audit(db, agent_id=access.actor_id, action="ccp.shared.read",
                    resource="cognition.expression.filter", decision="allow",
                    detail={"source_bank": source.scope.bank, "target_bank": target.scope.bank,
                            "source_domain": source.domain, "target_domain": target.domain,
                            "source_scope_sha256": _scope_hash(source), "target_scope_sha256": _scope_hash(target),
                            "grant_id": target_grant.id, "grant_revision": target_grant.revision,
                            "rendered_refs": [item["state"]["ref"] for item in items]}),
            )
            if not gate.allowed:
                raise _reject(gate.code)
        return {"domain": "shared" if cross else target.domain, "items": items, "gate": asdict(gate)}

    @app.post(f"{base}/expression/withdraw")
    def withdraw(body: WithdrawIn, request: Request):
        scope = body.projection()
        access = _access(request, scope, _WRITE)
        _gate(scope, operation="write", kind="expression")
        with db.transaction() as conn:
            grant = _grant(conn, request, access, scope, _WRITE)
            snapshot = _scoped_snapshot(conn, scope)
            row = snapshot.rows.get(body.ref)
            if row is None or (grant and row["actor_id"] != access.actor_id
                               and "ccp.withdraw" not in grant.permissions):
                raise _reject("source_unavailable", 404)
            def recheck():
                return _grant(conn, request, access, scope, _WRITE) is not None or access.is_node_admin
            plan = snapshot.removal(body.ref, recheck)
            if plan is None:
                raise _reject("closure_unavailable", 409)
            conn.execute(
                """INSERT OR IGNORE INTO source_revision_tombstones
                   (bank_id,root_source_id,content_hash,reason,actor,created_at) VALUES (?,?, '',?,?,?)""",
                (scope.scope.bank, row["source_id"], "ccp_withdrawal", access.actor_id, _now().isoformat()),
            )
            receipt = audit(db, agent_id=access.actor_id, action="ccp.withdraw",
                            resource=row["source_id"], decision="allow", detail={"affected_count": len(plan.impacted)})
            recheck()
        return {"withdrawn": body.ref, "impacted": [node.ref for node in plan.impacted], "audit_ref": receipt}

    @app.post(f"{base}/ccp/attempts")
    def attempt(body: AttemptIn, request: Request):
        return store(body, request, kind="attempt")

    @app.post(f"{base}/ccp/handoff")
    def handoff(body: HandoffIn, request: Request):
        return store(body, request, kind="handoff")

    @app.post(f"{base}/ccp/handoff/project")
    def handoff_project(body: HandoffProjectIn, request: Request):
        scope = body.projection()
        access = _access(request, scope, _READ)
        _read_scope(scope, "WCD")
        conditions = _task(body, scope)
        with db.exclusive() as conn:
            _grant(conn, request, access, scope, _READ)
            snapshot = _scoped_snapshot(conn, scope)
            row = snapshot.rows.get(body.ref)
            def visible(ref):
                view = _present(snapshot, ref, requested=True, at=_now(), superseded=frozenset())
                return bool(view and view.render)
            if row is None or row["kind"] != "handoff" or not visible(body.ref):
                raise _reject("source_unavailable", 404)
            data = _payload(row)
            if data["conditions"] != body.conditions.model_dump():
                raise _reject("source_unavailable", 404)
            attempts = []
            for item in snapshot.rows.values():
                if item["kind"] != "attempt" or not visible(item["id"]):
                    continue
                value = _payload(item)
                if value["conditions"] != data["conditions"]:
                    continue
                evidence = tuple(sorted(snapshot.rows[dep]["source_id"] for dep in snapshot.parents[item["id"]]))
                attempts.append(Attempt(
                    item["id"], evidence[0] if evidence else item["source_id"], conditions, value["outcome"],
                    _time(value["observed_at"]), _time(item["recorded_at"]), "user",
                    evidence, tuple(value["blockers"]),
                ))
            trajectory = conditional_trajectory(
                attempts, conditions=conditions, as_of=_now(), enabled=True, visible=lambda row: visible(row.ref),
                recheck=lambda: _grant(conn, request, access, scope, _READ) is not None or access.is_node_admin,
                min_roots=2, scan_limit=LIMIT, prior_alpha=1, prior_beta=1,
            )
            coverage = _coverage(service, request, access, scope, body.task_id, data["permit_ref"]) if (
                data["permit_ref"] and request.headers.get("x-write-permit-id")) else None
            _grant(conn, request, access, scope, _READ)
            return jsonable_encoder({
                "domain": "WCD", "source_ref": row["source_id"], "decision_path": data["decisions"],
                "artifact_version": data["artifact_version"], "task_conditions": asdict(conditions),
                "unverified_items": [{"text": text, "status": "NeedsReview"} for text in data["unverified_items"]],
                "approved_coverage": coverage,
                "coverage_status": "verified_receipt" if coverage else "unverified",
                "trajectory": trajectory,
            })

    @app.post(f"{base}/narrative/project")
    def narrative(body: Routed, request: Request):
        scope = body.projection()
        access = _access(request, scope, _READ)
        _read_scope(scope, "PCD")
        with db.exclusive() as conn:
            _grant(conn, request, access, scope, _READ)
            snapshot = _scoped_snapshot(conn, scope)
            now, superseded = _now(), _superseded(snapshot)
            episodes = []
            for ref, row in snapshot.rows.items():
                view = _present(snapshot, ref, requested=True, at=now, superseded=superseded)
                if view and view.render:
                    episodes.append(NarrativeEpisode(scope.scope, ref, None, _time(row["recorded_at"]), (row["source_id"],)))
            origins = {ref for episode in episodes for ref in episode.observation_refs}
            result = project_narrative(
                episodes, (), scope=scope.scope, as_of=now, scan_limit=LIMIT, visible=lambda _: True,
                reference_visible=origins.__contains__, revision_links={},
                recheck=lambda: _grant(conn, request, access, scope, _READ) is not None or access.is_node_admin,
            )
            return jsonable_encoder({"domain": "PCD", "narrative": result})
