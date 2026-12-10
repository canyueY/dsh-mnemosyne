# -*- coding: utf-8 -*-
"""FastAPI REST：统一前缀 /api/v1，全部委托 MemoryService。"""

from __future__ import annotations

import os
import secrets
import uuid
from functools import wraps
from typing import Any, Callable

from fastapi import Body, Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from cognitive_memory.governance import http_write_permits as http_permits
from cognitive_memory.governance.access import AccessContext, make_access_dep, resolve_access
from cognitive_memory.storage.startup_mode import StartupReadOnlyError, rejection_for_request

from cognitive_memory.core.service import ConflictError, MemoryService, NotFoundError
from cognitive_memory.memory.banks import UnknownMemoryBankError
from cognitive_memory.cognition.loop_models import CognitiveTask, LearningProposal, ProfileHypothesis, TaskFeedback, ValidationSuite
from cognitive_memory.domain.models import (
    AnswerSelectIn,
    SessionCheckpointIn,
    SessionDeliveryIn,
    SessionMessageIn,
    SessionResumeIn,
    UsageReceiptIn,
    UsageReportIn,
    SessionConsolidateIn,
    ExecutionPlanIn,
    ExecutionObserveIn,
    AuthorityTransitionIn,
    CapabilityCheckIn,
    CapabilitySetIn,
    ChangeDetectIn,
    ChangePlanApplyIn,
    ChangePlanBuildIn,
    ClaimEvidenceIn,
    ClaimMergeIn,
    ClaimParseIn,
    ClaimProposeIn,
    ClaimRedirectIn,
    ClaimRelateIn,
    ClaimSplitIn,
    ClaimRetractIn,
    ClaimExpireIn,
    ClaimSupersedeIn,
    ClaimTransitionIn,
    ClaimVerifyIn,
    FaultPipelineIn,
    FaultCaseIn,
    EvidenceIndependenceIn,
    EvidenceObjectCreateIn,
    AbAssignIn,
    AbOutcomeIn,
    AbReportIn,
    ExperienceCreateIn,
    KnowledgeFromSchemaIn,
    KnowledgeProposeIn,
    KnowledgeStatusIn,
    MetaControllerIn,
    StrategyLogIn,
    StrategyOfflineEvalIn,
    StrategyPropensityIn,
    StrategyProposeIn,
    TmsJustificationIn,
    TmsPropagateIn,
    ValueAdaptIn,
    CognitiveChangePlanApplyIn,
    CognitiveChangePlanIn,
    ContextBuildIn,
    EmotionExtractIn,
    EmotionPatternScanIn,
    EvidenceLink,
    FeedbackIn,
    MemoryProposeIn,
    MemoryRelationIn,
    MemoryUpdateIn,
    ObservationIn,
    PatternScanIn,
    ReevaluateIn,
    ReflectionIn,
    RetrieveIn,
    SchemaAccommodateIn,
    SchemaAssimilateIn,
    SchemaDiscoverIn,
    SearchQuery,
    TaskCreateIn,
    ValueAnalyzeIn,
)


def create_app(
    service: MemoryService,
    *,
    access_token: str,
    api_prefix: str = "/api/v1",
    startup_read_only: bool = False,
    u3_observability: bool | None = None,
    wp07_operations: bool | None = None,
    managed_release: dict | None = None,
) -> FastAPI:
    app = FastAPI(title="DSH Cognitive Memory", version="0.1.0")
    app.state.service = service
    app.state.access_token = access_token
    app.state.startup_read_only = bool(startup_read_only)
    telemetry = None
    if managed_release is not None:
        u3_observability = wp07_operations = False
    canary = frozenset(managed_release["canary_grants"]) if (
        managed_release and managed_release["mode"] == "canary"
    ) else None
    if u3_observability is None:
        u3_observability = os.environ.get("MNEMOSYNE_U3_OBSERVABILITY") == "1"
    if u3_observability and not (startup_read_only or service.db.startup_read_only):
        from cognitive_memory.tracing.runtime_telemetry import RuntimeTelemetry
        telemetry = RuntimeTelemetry(service.db)
    app.state.u3_telemetry = telemetry
    if wp07_operations is None:
        wp07_operations = os.environ.get("MNEMOSYNE_WP07_OPERATIONS") == "1"
    app.state.wp07_operations = bool(wp07_operations and not startup_read_only and not service.db.startup_read_only)

    def require_token(
        authorization: str | None = Header(default=None),
        x_memory_token: str | None = Header(default=None),
    ) -> None:
        token = None
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        elif x_memory_token:
            token = x_memory_token.strip()
        expected = app.state.access_token
        if not expected or not token or not secrets.compare_digest(token, expected):
            raise HTTPException(status_code=401, detail={"code": "unauthorized", "message": "invalid token"})

    @app.middleware("http")
    async def add_request_id(request: Request, call_next: Callable):
        if canary is not None:
            read_routes = {("GET", "/healthz"), ("GET", f"{pref}/health"),
                           ("POST", f"{pref}/memories/search")}
            action = (request.method, request.url.path)
            if action not in read_routes:
                if action != ("POST", f"{pref}/events/peer"):
                    return JSONResponse(status_code=403, content={"code": "release_canary_scope"})
                try:
                    from starlette.concurrency import run_in_threadpool

                    access = await run_in_threadpool(resolve_access, request, permission="memory.write",
                                                     resource="release.canary", allow_node=False)
                except HTTPException:
                    return JSONResponse(status_code=403, content={"code": "release_canary_scope"})
                if access.grant_id not in canary:
                    return JSONResponse(status_code=403, content={"code": "release_canary_scope"})
                request.state.release_canary_grants = canary
        if getattr(app.state, "startup_read_only", False):
            reason = rejection_for_request(request.method, request.url.path, request.query_params)
            if reason:
                return JSONResponse(
                    status_code=403,
                    content={"code": "startup_read_only", "message": reason},
                )
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex
        request.state.request_id = rid
        if telemetry is None:
            response: Response = await call_next(request)
        else:
            from starlette.concurrency import run_in_threadpool

            foreground = not request.url.path.startswith(f"{pref}/cognition/u3/operations")
            stamp = telemetry.begin(foreground=foreground)
            request.state.u3_stamp = stamp
            status = 500
            try:
                response = await call_next(request)
                status = response.status_code
                response.headers["X-Mnemosyne-Trace-Id"] = stamp[0]
            finally:
                receipt = telemetry.finish(stamp, status=status, foreground=foreground,
                                           tool_header=request.headers.get("x-mnemosyne-tool-run"))
                await run_in_threadpool(telemetry.measure, **receipt)
        response.headers["X-Request-Id"] = rid
        return response

    @app.exception_handler(StartupReadOnlyError)
    async def _read_only(_req: Request, exc: StartupReadOnlyError):
        return JSONResponse(
            status_code=403,
            content={"code": "startup_read_only", "message": exc.code},
        )

    @app.exception_handler(NotFoundError)
    async def _nf(_req: Request, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"code": exc.code, "message": str(exc)})

    @app.exception_handler(ConflictError)
    async def _cf(_req: Request, exc: ConflictError):
        return JSONResponse(status_code=409, content={"code": exc.code, "message": str(exc)})

    @app.exception_handler(UnknownMemoryBankError)
    async def _unknown_bank(_req: Request, _exc: UnknownMemoryBankError):
        return JSONResponse(status_code=400, content={"code": "unknown_memory_bank", "message": "Unknown memory bank"})
    pref = api_prefix.rstrip("/") or "/api/v1"

    @app.get(f"{pref}/health")
    def health(_: None = Depends(require_token)) -> dict[str, Any]:
        body = service.health()
        body["startup_read_only"] = bool(getattr(app.state, "startup_read_only", False))
        runtime = getattr(app.state, "runtime", None)
        thread = getattr(runtime, "_thread", None)
        body["dispatcher_started"] = bool(thread is not None and thread.is_alive())
        return body

    # 启动握手可无 token 探测进程存活（仅返回 ok，不含业务数据）
    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"ok": "true"}

    @app.get(f"{pref}/cognition/health/probes")
    def cognition_health_probes(
        include_write_probe: bool = False,
        write_probe_namespace: str | None = None,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.health.probes")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.tracing.health_probes import CognitiveHealthProbes

        result = CognitiveHealthProbes(service.db).probe(
            include_write_probe=bool(include_write_probe),
            write_probe_namespace=write_probe_namespace,
        )
        result["_actor"] = access.actor_id
        return result

    @app.get(f"{pref}/cognition/health/explain")
    def cognition_health_explain(
        subject: str = "health",
        ref_id: str | None = None,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.health.explain")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.tracing.health_probes import CognitiveHealthProbes

        result = CognitiveHealthProbes(service.db).explain(subject=subject, ref_id=ref_id)
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/memories/search")
    def search(
        body: SearchQuery,
        request: Request,
    ) -> dict[str, Any]:
        # Node token OR agent grant (memory.read); agent 时按 bank 执法
        bank = None
        banks = getattr(body, "banks", None)
        if isinstance(banks, list) and banks:
            bank = str(banks[0])
        access = resolve_access(
            request, permission="memory.read", bank=bank, resource="memories.search"
        )
        if not access.is_node_admin and any(b not in (access.banks or []) for b in (body.banks or ["personal"])):
            raise HTTPException(status_code=403,detail={"code":"bank_denied"})
        rows = service.search(body)
        items = [m.model_dump() for m in rows]
        from cognitive_memory.scenario.store import ScenarioStore

        tid = (request.headers.get("x-task-context-id") or "").strip()
        gated = ScenarioStore(service.db).apply_access_gate(
            access=access, task_context_id=tid, items=items
        )
        out_items = gated.get("items") or []
        pack = {
            "items": out_items,
            "count": len(out_items),
            "actor": access.actor_id,
            "actor_kind": access.kind,
            "scenario_gate": {k: gated[k] for k in gated if k != "items"},
        }
        if gated.get("ok") is False:
            pack["ok"] = False
            pack["detail"] = gated.get("detail")
            pack["note"] = gated.get("note")
            pack["status"] = gated.get("status")
        return pack

    @app.get(f"{pref}/shallow/policy")
    def shallow_policy(_: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.memory.shallow import policy
        return policy()

    @app.post(f"{pref}/shallow/{{memory_id}}/select")
    def shallow_select(memory_id: str, body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.memory.shallow import select
        if body.get("confirm") is not True:
            raise HTTPException(status_code=400, detail="confirm_required")
        try:
            return select(service, memory_id, reason=str(body.get("reason") or ""), actor="node_admin")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get(f"{pref}/memories/{{memory_id}}")
    def get_memory(
        memory_id: str,
        include_evidence: bool = False,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="memories.get")),
    ) -> dict[str, Any]:
        out = service.get_memory(memory_id, include_evidence=include_evidence)
        if isinstance(out, dict):
            out = dict(out)
            out["_actor"] = access.actor_id
        return out

    @app.post(f"{pref}/memories")
    def propose(
        body: MemoryProposeIn,
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="memories.propose")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.policy import PolicyDeniedError

        if not access.is_node_admin and body.idempotency_key:
            body=body.model_copy(update={"idempotency_key":f"agent:{access.actor_id}:{body.bank_id}:{body.idempotency_key}"})
        try:
            dump = service.propose_memory(body).model_dump()
        except PolicyDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"code": exc.code, "message": str(exc), "policy": exc.policy},
            ) from exc
        dump["_actor"] = access.actor_id
        return dump

    @app.patch(f"{pref}/memories/{{memory_id}}")
    def update(
        memory_id: str,
        body: MemoryUpdateIn,
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="memories.update")),
    ) -> dict[str, Any]:
        dump = service.update_memory(memory_id, body).model_dump()
        dump["_actor"] = access.actor_id
        return dump

    @app.delete(f"{pref}/memories/{{memory_id}}")
    def forget(
        request: Request,
        memory_id: str,
        hard: bool = False,
        confirm: bool = False,
    ) -> dict[str, Any]:
        if hard and not confirm:
            raise HTTPException(
                status_code=400,
                detail={"code": "confirm_required", "message": "hard delete requires confirm=true"},
            )
        with service.db.transaction():
            access = resolve_access(
                request,
                permission="memory.delete" if hard else "memory.write",
                resource="memories.forget.hard" if hard else "memories.forget",
                require_capability_id="MEMORY_HARD_DELETE" if hard else None,
            )
            out = service.forget_memory(memory_id, hard=hard, actor=access.actor_id)
        if isinstance(out, dict):
            out = dict(out)
            out["_actor"] = access.actor_id
        return out

    @app.post(f"{pref}/observations")
    def observations(
        body: ObservationIn,
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="observations.create")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.policy import PolicyDeniedError
        from cognitive_memory.ingestion import ingest_observation
        from cognitive_memory.governance.ingestion import IngestionGovernanceError

        try:
            obs = ingest_observation(service, body)
        except PolicyDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"code": exc.code, "message": str(exc), "policy": exc.policy},
            ) from exc
        except IngestionGovernanceError as exc:
            status = 202 if exc.decision.get("action") == "quarantine" else 403
            raise HTTPException(
                status_code=status,
                detail={"code": "ingestion_quarantined" if status == 202 else "ingestion_denied", "message": exc.decision.get("reason"), "decision": exc.decision},
            ) from exc
        # P2：同事务写 SQLite+FTS → PERSISTED 与 INDEXED 同时成立；字段分列便于日后外置索引
        dump = obs.model_dump()
        dump["persisted_ok"] = True
        dump["retrieval_ready"] = True
        # 写入成功 ≠ 内容 verified；阶段名 INDEXED 表示可检索，非认识论认证
        dump["write_stages"] = ["RECEIVED", "NORMALIZED", "PERSISTED", "INDEXED"]
        dump["auto_verified"] = False
        dump["_actor"] = access.actor_id
        return dump

    @app.get(f"{pref}/ingestion/profiles")
    def ingestion_profiles(
        _: None = Depends(make_access_dep(permission="memory.read", resource="ingestion.profiles")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import list_profiles

        items = list_profiles(service.db)
        return {"ok": True, "items": items, "count": len(items)}

    @app.get(f"{pref}/ingestion/effective")
    def ingestion_effective(
        profile_id: str | None = None,
        bank_id: str | None = None,
        task_id: str | None = None,
        _: None = Depends(make_access_dep(permission="memory.read", resource="ingestion.effective")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import resolve_effective_profile

        return resolve_effective_profile(
            service.db,
            profile_id=profile_id,
            bank_id=bank_id,
            task_id=task_id,
        )

    @app.post(f"{pref}/ingestion/profiles")
    def ingestion_profile_upsert(
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="ingestion.profiles.write")),
    ) -> dict[str, Any]:
        if not access.is_node_admin:
            raise HTTPException(status_code=403, detail={"code": "user_authority_required", "message": "only the user/node administrator can change ingestion profiles"})
        from cognitive_memory.governance.ingestion import upsert_profile

        try:
            profile = upsert_profile(
                service.db,
                profile_id=str(body.get("profile_id") or ""),
                name=str(body.get("name") or body.get("profile_id") or ""),
                mode=str(body.get("mode") or "tiered"),
                config=body.get("config") if isinstance(body.get("config"), dict) else {},
                actor=access.actor_id,
                note=str(body.get("note") or ""),
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": str(exc)}) from exc
        return {"ok": True, "profile": profile}

    @app.get(f"{pref}/ingestion/profiles/{{profile_id}}/versions")
    def ingestion_profile_versions(
        profile_id: str,
        limit: int = 50,
        _: None = Depends(make_access_dep(permission="memory.read", resource="ingestion.profiles.versions")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import list_profile_versions

        items = list_profile_versions(service.db, profile_id, limit=limit)
        return {"ok": True, "profile_id": profile_id, "items": items, "count": len(items)}

    @app.post(f"{pref}/ingestion/simulate")
    def ingestion_simulate(
        body: dict[str, Any],
        _: None = Depends(make_access_dep(permission="memory.read", resource="ingestion.simulate")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import evaluate_ingestion

        content = str(body.get("content") or "")
        if not content.strip():
            raise HTTPException(status_code=422, detail={"code": "content_required"})
        decision = evaluate_ingestion(
            service.db,
            content=content,
            source_kind=str(body.get("source_kind") or "user_statement"),
            producer=str(body.get("producer") or "dsh"),
            profile_id=body.get("profile_id"),
            metadata=body.get("metadata") if isinstance(body.get("metadata"), dict) else {},
            mode=body.get("mode"),
        )
        return {"ok": True, "decision": decision, "side_effects": False}

    @app.get(f"{pref}/ingestion/decisions")
    def ingestion_decisions(
        limit: int = 100,
        quarantine_only: bool = False,
        _: None = Depends(make_access_dep(permission="memory.read", resource="ingestion.decisions")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import list_decisions

        items = list_decisions(service.db, limit=limit, quarantine_only=quarantine_only)
        return {"ok": True, "items": items, "count": len(items), "quarantine_only": quarantine_only}

    @app.post(f"{pref}/ingestion/quarantine/{{quarantine_id}}/review")
    def ingestion_quarantine_review(
        quarantine_id: str,
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="ingestion.quarantine.review")),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ingestion import review_quarantine

        try:
            return {
                "ok": True,
                "review": review_quarantine(
                    service.db,
                    quarantine_id,
                    decision=str(body.get("decision") or ""),
                    actor=access.actor_id,
                    note=str(body.get("note") or ""),
                ),
            }
        except KeyError as exc:
            raise HTTPException(status_code=404, detail={"code": str(exc).strip("'")}) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": str(exc)}) from exc

    @app.get(f"{pref}/identities")
    def list_identities(
        kind: str | None = None,
        limit: int = 200,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.identity import list_principals

        items = list_principals(service.db, kind=kind, limit=limit)
        return {"items": [p.model_dump() for p in items], "count": len(items)}

    @app.post(f"{pref}/identities")
    def upsert_identity(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.identity import PrincipalUpsert, upsert_principal

        principal = upsert_principal(service.db, PrincipalUpsert.model_validate(body))
        return principal.model_dump()

    @app.get(f"{pref}/identities/{{principal_id}}")
    def get_identity(principal_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.identity import get_principal

        p = get_principal(service.db, principal_id)
        if not p:
            raise HTTPException(
                status_code=404,
                detail={"code": "not_found", "message": f"identity {principal_id}"},
            )
        return p.model_dump()

    # --- 同 Node 多 Agent：登记 ≠ 授权；grant 含范围/有效期/撤销/审计 ---
    @app.post(f"{pref}/agents/register")
    def agents_register(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.identity import register_agent

        return register_agent(
            service.db,
            agent_id=body.get("agent_id") or body.get("id"),
            display_name=str(body.get("display_name") or ""),
            metadata=dict(body.get("metadata") or {}),
        )

    @app.post(f"{pref}/agents/{{agent_id}}/grants")
    def agents_issue_grant(
        agent_id: str, request: Request, body: dict[str, Any], _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.governance.remaining_operations import normalize
        from cognitive_memory.identity import AgentAccessError, issue_grant

        try:
            return http_permits.apply(
                service, request, "grant.issue", agent_id, body,
                lambda _: issue_grant(service.db, agent_id, **normalize("grant.issue", body)),
            )
        except AgentAccessError as exc:
            raise HTTPException(400, detail={"code": exc.code}) from exc

    @app.get(f"{pref}/agents/grants")
    def agents_list_grants(
        limit: int = 200, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.identity import list_grants

        items = list_grants(service.db, limit=limit)
        return {"items": items, "count": len(items)}

    @app.post(f"{pref}/agents/{{agent_id}}/revoke")
    def agents_revoke(
        agent_id: str, request: Request, body: dict[str, Any] | None = None,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.identity import revoke_grant

        payload = body or {}
        return http_permits.apply(
            service, request, "grant.revoke", agent_id, payload,
            lambda _: revoke_grant(service.db, agent_id, reason=str(payload.get("reason") or "")),
        )

    @app.post(f"{pref}/agents/check")
    def agents_check(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        """运维侧试算：用明文 agent_token 检查权限（不替代业务入口）。"""
        from cognitive_memory.identity import AgentAccessError, require_agent_access

        try:
            grant = require_agent_access(
                service.db,
                str(body.get("agent_id") or ""),
                str(body.get("agent_token") or ""),
                permission=str(body.get("permission") or "memory.read"),
                bank=body.get("bank"),
                resource=str(body.get("resource") or "check"),
            )
            return {"ok": True, "grant": grant.to_dict()}
        except AgentAccessError as exc:
            return {"ok": False, "code": exc.code, "message": str(exc)}

    @app.get(f"{pref}/agents/audit")
    def agents_audit(
        agent_id: str | None = None,
        limit: int = 100,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.identity import list_audit

        items = list_audit(service.db, agent_id=agent_id, limit=limit)
        return {"items": items, "count": len(items)}

    @app.post(f"{pref}/agents/act/search")
    def agents_act_search(body: dict[str, Any]) -> dict[str, Any]:
        """Agent 入口：须 agent_id + agent_token；按 grant 隔离 Bank。"""
        from cognitive_memory.identity import AgentAccessError, require_agent_access

        agent_id = str(body.get("agent_id") or "")
        token = str(body.get("agent_token") or "")
        bank = "personal" if body.get("bank") is None else str(body["bank"])
        try:
            require_agent_access(
                service.db,
                agent_id,
                token,
                permission="memory.read",
                bank=bank,
                resource="memories.search",
            )
        except AgentAccessError as exc:
            raise HTTPException(
                status_code=403, detail={"code": exc.code, "message": str(exc)}
            ) from exc
        q = SearchQuery(
            query=str(body.get("query") or ""),
            limit=int(body.get("limit") or 20),
            banks=[bank],
        )
        memories = service.search(q)
        items = [m.model_dump() if hasattr(m, "model_dump") else dict(m) for m in memories]
        return {
            "ok": True,
            "agent_id": agent_id,
            "bank": bank,
            "count": len(items),
            "items": items,
        }

    @app.post(f"{pref}/evidence")
    def evidence_attach(body: EvidenceLink, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.evidence import EvidenceAttachIn
        from cognitive_memory.evidence.object_store import EvidenceObjectStore

        legacy = service.attach_evidence(
            EvidenceAttachIn(
                memory_id=body.memory_id,
                observation_id=body.observation_id,
                relation=body.relation.value
                if hasattr(body.relation, "value")
                else str(body.relation),
                note=body.note,
                confidence=body.confidence,
                evidence_kind=body.evidence_kind,  # type: ignore[arg-type]
                validation_state=body.validation_state,  # type: ignore[arg-type]
                producer=body.producer,
                metadata=body.metadata,
            )
        )
        # P3: also materialize first-class Evidence (never invent observation_id)
        obj = EvidenceObjectStore(service.db).from_legacy_memory_link(
            memory_id=body.memory_id,
            observation_id=body.observation_id,
            relation=body.relation.value
            if hasattr(body.relation, "value")
            else str(body.relation),
            producer=body.producer or "",
        )
        pack = legacy.model_dump(mode="json") if hasattr(legacy, "model_dump") else dict(legacy)
        pack["evidence_object"] = obj.get("evidence")
        pack["evidence_object_ok"] = bool(obj.get("ok"))
        return pack

    @app.post(f"{pref}/evidences")
    def evidences_create(
        body: EvidenceObjectCreateIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="evidences.create")
        ),
    ) -> dict[str, Any]:
        _ = access
        from cognitive_memory.evidence.object_store import EvidenceObjectStore
        from cognitive_memory.governance.policy import PolicyDeniedError
        from cognitive_memory.governance.workspace import assert_workspace_authorized

        try:
            assert_workspace_authorized(service.db, dict(body.metadata or {}), action="ingest")
        except PolicyDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"code": exc.code, "message": str(exc), "policy": exc.policy},
            ) from exc
        return EvidenceObjectStore(service.db).create(
            source_type=body.source_type,
            source_ref=body.source_ref,
            bank_id=body.bank_id,
            content_for_fingerprint=body.content,
            producer=body.producer,
            role_hint=body.role_hint,
            legacy_memory_id=body.legacy_memory_id,
            root_source_id=body.root_source_id,
            metadata=body.metadata,
            revision=getattr(body, "revision", None),
            coverage=getattr(body, "coverage", None),
            source_role=getattr(body, "source_role", None),
            apply_source_contract=True,
        )

    @app.get(f"{pref}/evidences/{{evidence_id}}")
    def evidences_get(
        evidence_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="evidences.get")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.evidence.derivation import DerivationStore
        from cognitive_memory.evidence.object_store import EvidenceObjectStore

        with service.db.exclusive():
            ev = EvidenceObjectStore(service.db).get(evidence_id)
            if ev and (access.is_node_admin or ev["bank_id"] in (access.banks or [])):
                source = ev["metadata"].get("source_ref")
                source_hash = str(source.get("content_hash") or "") if isinstance(source, dict) else ""
                if ev["validation_state"] not in {"revoked", "invalid"} and not DerivationStore(
                    service.db
                ).is_tombstoned(
                    root_source_id=ev["root_source_id"],
                    bank_id=ev["bank_id"],
                    content_hash=source_hash,
                )["tombstoned"]:
                    return {"ok": True, "evidence": ev}

        raise HTTPException(
            status_code=404, detail={"code": "not_found", "message": "resource_unavailable"}
        )

    @app.post(f"{pref}/write-permits")
    def issue_write_permit(request: Request, body: http_permits.IssueIn,
                           _: None = Depends(require_token)) -> dict[str, Any]:
        if body.operation.startswith("policy.") and not app.state.wp07_operations:
            raise HTTPException(409, detail="wp07_operations_disabled")
        return http_permits.issue(service, request, body)

    @app.get(f"{pref}/write-permits/{{permit_id}}/receipt")
    def read_write_permit(permit_id: str, request: Request) -> dict[str, Any]:
        return http_permits.read(service, request, permit_id)

    @app.post(f"{pref}/evidences/{{evidence_id}}/assessment")
    def evidence_assessment(
        evidence_id: str, request: Request, body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.admin", resource="evidences.assess")),
    ) -> dict[str, Any]:
        if not access.is_node_admin:
            raise HTTPException(status_code=403, detail={"code":"node_admin_required"})
        from cognitive_memory.evidence.object_store import EvidenceObjectStore
        return http_permits.apply(service, request, "evidence.assess", evidence_id, body,
            lambda actor: EvidenceObjectStore(service.db).assess(
                evidence_id, state=str(body.get("state") or "unverified"),
                actor=actor, provenance_chain=body.get("provenance_chain"),
            ), access=access)

    @app.post(f"{pref}/evidences/independence")
    def evidences_independence(
        body: EvidenceIndependenceIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="evidences.independence")
        ),
    ) -> dict[str, Any]:
        _ = access
        from cognitive_memory.evidence.object_store import EvidenceObjectStore

        return EvidenceObjectStore(service.db).independence_conflict(body.evidence_ids)

    @app.get(f"{pref}/memories/{{memory_id}}/evidence")
    def evidence_list(memory_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        items = service.list_evidence(memory_id)
        return {"items": items, "count": len(items)}

    @app.get(f"{pref}/banks")
    def banks(_: None = Depends(require_token)) -> dict[str, Any]:
        items = service.list_banks()
        return {"items": items, "count": len(items)}

    @app.get(f"{pref}/authority")
    def authority_get(_: None = Depends(require_token)) -> dict[str, Any]:
        return service.get_authority()

    @app.post(f"{pref}/authority/transition")
    def authority_transition(
        body: AuthorityTransitionIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        return service.transition_authority(
            body.state,
            reason=body.reason,
            allow_dual=body.allow_dual,
            actor=body.actor,
        )

    @app.get(f"{pref}/authority/cutover/preview")
    def authority_cutover_preview(_: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.cutover import preview_cutover

        return preview_cutover(service)

    @app.post(f"{pref}/authority/cutover/execute")
    def authority_cutover_execute(
        body: dict[str, Any], _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.governance.cutover import execute_cutover

        return execute_cutover(
            service,
            target=body.get("target"),
            confirm=bool(body.get("confirm")),
            allow_dual=bool(body.get("allow_dual")),
            reason=str(body.get("reason") or ""),
            actor=str(body.get("actor") or "api"),
        )

    @app.post(f"{pref}/adoption/export")
    def adoption_export(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        """导出 Interchange JSONL（可选 bank 范围）；默认 enforce allow_forward。"""
        from pathlib import Path as _P

        from cognitive_memory.migration.export_interchange import (
            export_interchange_jsonl,
            memories_to_interchange,
        )

        limit = int(body.get("limit") or 500)
        out = str(body.get("path") or "")
        if not out:
            root = _P(service.db.path).resolve().parent.parent
            out = str(root / "exports" / "interchange-export.jsonl")
        enforce = body.get("enforce_forward_policy")
        if enforce is None:
            enforce = True
        records = memories_to_interchange(
            service, limit=limit, enforce_forward_policy=bool(enforce)
        )
        banks = body.get("banks")
        if isinstance(banks, list) and banks:
            allow = {str(b) for b in banks}
            records = [r for r in records if str((r.extensions or {}).get("bank_id") or "personal") in allow]
        result = export_interchange_jsonl(records, _P(out))
        skipped = getattr(service, "_last_export_policy_skipped", []) or []
        result["policy_skipped"] = skipped
        result["policy_skipped_count"] = len(skipped)
        return result

    @app.get(f"{pref}/contract")
    def contract(_: None = Depends(require_token)) -> dict[str, Any]:
        return service.service_contract()

    @app.post(f"{pref}/feedback")
    def feedback(body: FeedbackIn, _: None = Depends(require_token)) -> dict[str, Any]:
        return service.feedback(body)

    @app.post(f"{pref}/contexts/build")
    def contexts(body: ContextBuildIn, _: None = Depends(require_token)) -> dict[str, Any]:
        return service.build_context(body).model_dump()

    from cognitive_memory.retrieval.mcre_routes import register as register_mcre

    register_mcre(app, service, pref)
    from cognitive_memory.perception.sensenow_mcp import register_sensenow_mcp

    register_sensenow_mcp(app, service)

    @app.post(f"{pref}/retrieve")
    def retrieve(
        request: Request,
        body: RetrieveIn,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="retrieve")),
    ) -> dict[str, Any]:
        """统一检索：Planner → 召回/过滤/排序；结果态含 NOT_NEEDED/FAILED。"""
        from cognitive_memory.retrieval.pipeline import run_retrieve
        from cognitive_memory.retrieval.result import finalize_retrieval
        from cognitive_memory.scenario.store import ScenarioStore

        def _denied(detail: str) -> dict[str, Any]:
            return finalize_retrieval({
                "ok": False,
                "status": "NOT_NEEDED",
                "detail": detail,
                "context_status": "unavailable",
                "items": [],
                "fragments": [],
                "count": 0,
                "brief": "",
                "token_estimate": 0,
                "retrieval_ready": False,
                "note": detail,
            })

        header_tid = (request.headers.get("x-task-context-id") or "").strip()
        tid = header_tid or str(body.task_context_id or "").strip()
        scn = ScenarioStore(service.db)
        ctx = scn.get_task_context(tid) if tid else None
        if not access.is_node_admin:
            denial = scn.bind_task_context(access, ctx)
            if denial:
                return _denied(denial)
        from cognitive_memory.context.request import request_context
        from cognitive_memory.retrieval.packing import pack_snapshot

        req_ctx = request_context(
            access,
            request_id=(request.headers.get("x-request-id") or "").strip(),
            task_context_id=tid,
            token_budget=body.token_budget,
            experience_refs=list(body.experience_refs or []),
            strategy_refs=list(body.strategy_refs or []),
        )
        pack = run_retrieve(
            service,
            query=body.query,
            force=body.force,
            limit=body.limit,
            mode=body.mode,
            spatiotemporal_rerank=body.spatiotemporal_rerank,
            emotion_rerank=body.emotion_rerank,
            semantic_assist=bool(body.semantic_assist),
            semantic_weight=float(body.semantic_weight),
            ab_experiment=bool(body.ab_experiment),
            ab_subject_key=str(body.ab_subject_key or ""),
            token_budget=body.token_budget,
            types=body.types,
            domain=body.domain,
            scene_id=body.scene_id,
            scene_version=body.scene_version,
            banks=None if access.is_node_admin else list(access.banks or []),
        )
        pack["request"] = req_ctx.to_dict()
        if ctx is None:
            pack["scope"] = "node_admin_unscoped_not_scenario"
            return finalize_retrieval(pack)
        gated = scn.filter_items(
            pack.get("items") or [],
            ctx,
            grant_banks=None if access.is_node_admin else list(access.banks or []),
        )
        if gated.get("ok") is False:
            return _denied(str(gated.get("detail") or "scenario_required"))
        pack["items"] = gated.get("items") or []
        packed = pack_snapshot(
            pack["items"],
            token_budget=body.token_budget
            if body.token_budget is not None
            else int(getattr(service, "context_token_budget", 1200) or 1200),
        )
        if pack["items"] and packed.get("fits") is False and not packed.get("fragments"):
            pack["items"] = []
            pack["count"] = 0
            pack["fragments"] = []
            pack["brief"] = ""
            pack["token_estimate"] = 0
            pack["retrieval_ready"] = False
            pack["status"] = "CONTEXT_UNAVAILABLE"
            pack["detail"] = "budget_insufficient"
            pack["context_status"] = "unavailable"
        else:
            pack["fragments"] = packed["fragments"]
            pack["brief"] = "" if packed.get("brief") is None else str(packed.get("brief"))
            pack["token_estimate"] = 0 if packed.get("token_estimate") is None else int(packed["token_estimate"])
            pack["count"] = len(pack["items"])
        pack["scenario_gate"] = {k: gated[k] for k in gated if k != "items"}
        return finalize_retrieval(pack)

    @app.post(f"{pref}/tasks")
    def create_task(body: TaskCreateIn, _: None = Depends(require_token)) -> dict[str, Any]:
        return service.create_task(body).model_dump()

    @app.get(f"{pref}/tasks/{{task_id}}")
    def get_task(task_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        return service.get_task(task_id).model_dump()

    # ---- P2–P5 spatiotemporal ----
    # 关系路由统一走 access 依赖：Bearer node_token（桥接/管理后台）或
    # X-Agent-Id + X-Agent-Token（Graph Studio 身份透传，按 grant 限权）。
    @app.post(f"{pref}/relations")
    def create_relation(body: MemoryRelationIn, access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="relations"))) -> dict[str, Any]:
        _ = access
        return service.link_memories(
            from_id=body.from_id,
            to_id=body.to_id,
            relation=body.relation,
            note=body.note,
            valid_from=body.valid_from,
            valid_until=body.valid_until,
            confidence=body.confidence,
            metadata=body.metadata,
        )

    @app.get(f"{pref}/memories/{{memory_id}}/relations")
    def get_relations(memory_id: str, access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="relations"))) -> dict[str, Any]:
        _ = access
        items = service.list_relations(memory_id)
        return {"items": items, "count": len(items)}

    @app.get(f"{pref}/relations/{{relation_id}}")
    def get_relation(relation_id: int, access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="relations"))) -> dict[str, Any]:
        _ = access
        item = service.get_relation(relation_id)
        if not item:
            raise HTTPException(status_code=404, detail="relation_not_found")
        return {"item": item}

    @app.patch(f"{pref}/relations/{{relation_id}}")
    def update_relation(relation_id: int, body: dict = Body(default_factory=dict), access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="relations"))) -> dict[str, Any]:
        _ = access
        allowed = ("relation", "note", "valid_from", "valid_until", "confidence", "metadata")
        fields = {k: v for k, v in (body or {}).items() if k in allowed}
        item = service.update_relation(relation_id, **fields)
        return {"ok": True, "item": item}

    @app.delete(f"{pref}/relations/{{relation_id}}")
    def delete_relation(relation_id: int, access: AccessContext = Depends(make_access_dep(permission="memory.delete", resource="relations"))) -> dict[str, Any]:
        _ = access
        result = service.delete_relation(relation_id)
        return {"ok": True, **result}

    def _conflict_gov():
        from cognitive_memory.cognition.conflict_governance import ConflictGovernance

        return ConflictGovernance(service)

    @app.get(f"{pref}/conflicts")
    def conflicts_list(
        kind: str = "",
        status: str = "",
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="conflicts.list")),
    ) -> dict[str, Any]:
        _ = access
        return _conflict_gov().list_cases(kind=kind, status=status)

    @app.get(f"{pref}/conflicts/{{case_id}}")
    def conflicts_get(
        case_id: str,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="conflicts.get")),
    ) -> dict[str, Any]:
        _ = access
        item = _conflict_gov().get_case(case_id)
        if not item:
            raise HTTPException(status_code=404, detail="conflict_not_found")
        return {"ok": True, "item": item}

    @app.post(f"{pref}/conflicts/{{case_id}}/analyze")
    def conflicts_analyze(
        case_id: str,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="conflicts.analyze")),
    ) -> dict[str, Any]:
        _ = access
        return _conflict_gov().analyze(case_id)

    @app.post(f"{pref}/conflicts/{{case_id}}/preview")
    def conflicts_preview(
        case_id: str,
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="conflicts.preview")),
    ) -> dict[str, Any]:
        _ = access
        return _conflict_gov().preview(case_id, body or {})

    @app.post(f"{pref}/conflicts/{{case_id}}/commit")
    def conflicts_commit(
        case_id: str, request: Request,
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="conflicts.commit")),
    ) -> dict[str, Any]:
        payload = dict(body or {})
        confirm = bool(payload.pop("confirm", False))
        payload.pop("actor", None)
        if not confirm:
            result = _conflict_gov().commit(case_id, payload, actor=access.actor_id, confirm=False)
        else:
            result = http_permits.apply(service, request, "conflict.commit", case_id, payload,
                lambda actor: _conflict_gov().commit(case_id, payload, actor=actor, confirm=True, rescan=False), access=access)
        if not result.get("ok"):
            code = 400 if result.get("detail") != "version_conflict" else 409
            if result.get("detail") == "conflict_not_found":
                code = 404
            raise HTTPException(status_code=code, detail=result)
        return result

    @app.post(f"{pref}/conflicts/{{case_id}}/rollback")
    def conflicts_rollback(
        case_id: str, request: Request,
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="conflicts.rollback")),
    ) -> dict[str, Any]:
        payload = dict(body or {})
        if not payload.get("confirm"):
            result = _conflict_gov().rollback_last(case_id, actor=access.actor_id, confirm=False)
        else:
            result = http_permits.apply(service, request, "conflict.rollback", case_id, {},
                lambda actor: _conflict_gov().rollback_last(case_id, actor=actor, confirm=True), access=access)
        if not result.get("ok"):
            raise HTTPException(status_code=400, detail=result)
        return result

    @app.get(f"{pref}/conflicts/{{case_id}}/history")
    def conflicts_history(
        case_id: str,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="conflicts.history")),
    ) -> dict[str, Any]:
        _ = access
        return _conflict_gov().history(case_id)

    @app.post(f"{pref}/changes/detect")
    def changes_detect(body: ChangeDetectIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.change_detect import detect_changes_for_observation

        result = detect_changes_for_observation(
            service,
            body.observation_id,
            dry_run=body.dry_run,
            apply_l2=body.apply_l2,
        )
        service.store_change_candidates(
            observation_id=body.observation_id,
            candidates=list(result.get("candidates") or []),
            dry_run=body.dry_run,
            applied=list(result.get("applied") or []),
        )
        return result

    @app.get(f"{pref}/changes/candidates")
    def changes_candidates(
        limit: int = 40,
        applied: str | None = "false",
        types: str | None = None,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        applied_flag: bool | None
        if applied is None or str(applied).strip().lower() in ("", "any", "all"):
            applied_flag = None
        elif str(applied).strip().lower() in ("1", "true", "yes"):
            applied_flag = True
        else:
            applied_flag = False
        type_list = [t.strip() for t in str(types or "").split(",") if t.strip()] or None
        items = service.list_change_candidates(
            limit=limit, applied=applied_flag, change_types=type_list
        )
        return {"ok": True, "items": items, "count": len(items)}

    @app.post(f"{pref}/changes/plans/record")
    def changes_plans_record(
        body: dict = Body(default_factory=dict),
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="change_plan.record")),
    ) -> dict[str, Any]:
        _ = access
        plan = dict(body or {})
        plan.setdefault("execution_status", "proposed")
        plan.setdefault("verification_status", "pending")
        plan.setdefault("approval_requirement", "human")
        plan.setdefault("change_type", plan.get("kind") or "workspace_plan")
        pid = service.store_change_plan(plan)
        return {"ok": True, "id": pid, "item": service.get_change_plan(pid), "note": "proposed only; not applied"}

    @app.post(f"{pref}/changes/plans")
    def changes_plans_build(body: ChangePlanBuildIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.change_plan import build_plans_for_observation

        return build_plans_for_observation(
            service,
            body.observation_id,
            dry_run=body.dry_run,
            persist=body.persist,
        )

    @app.post(f"{pref}/changes/plans/{{plan_id}}/mark")
    def changes_plans_mark(
        plan_id: str,
        body: dict = Body(default_factory=dict),
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="change_plan.mark")),
    ) -> dict[str, Any]:
        """Record execution_status after a governed apply. Does not mutate memories."""
        _ = access
        item = service.update_change_plan(
            plan_id,
            execution_status=str(body.get("execution_status") or ""),
            verification_status=body.get("verification_status"),
            payload_patch={"apply_result": body.get("result")} if body.get("result") is not None else None,
        )
        if not item:
            raise HTTPException(status_code=404, detail="plan_not_found")
        return {"ok": True, "item": item}

    @app.get(f"{pref}/changes/plans")
    def changes_plans_list(
        limit: int = 40,
        execution_status: str | None = None,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        items = service.list_change_plans(limit=limit, execution_status=execution_status)
        return {"ok": True, "items": items, "count": len(items)}

    @app.get(f"{pref}/changes/plans/{{plan_id}}")
    def changes_plans_get(
        plan_id: str,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="change_plan.get")),
    ) -> dict[str, Any]:
        _ = access
        item = service.get_change_plan(plan_id)
        if not item:
            raise HTTPException(status_code=404, detail="plan_not_found")
        return {"ok": True, "item": item}

    @app.post(f"{pref}/changes/plans/{{plan_id}}/apply")
    def changes_plans_apply(
        plan_id: str, request: Request,
        body: ChangePlanApplyIn,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.change_plan import apply_change_plan

    
        if not body.confirm:
            return apply_change_plan(service, plan_id, confirm=False)
        return http_permits.apply(service, request, "change_plan.apply", plan_id, {},
                                  lambda _: apply_change_plan(service, plan_id, confirm=True))


    @app.post(f"{pref}/changes/plans/{{plan_id}}/rollback")
    def changes_plans_rollback(plan_id: str, request: Request, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.change_plan import rollback_change_plan

        return http_permits.apply(service, request, "change_plan.rollback", plan_id, {},
                                  lambda _: rollback_change_plan(service, plan_id))

    @app.post(f"{pref}/interests/trends")
    def interests_trends(body: PatternScanIn, _: None = Depends(require_token)) -> dict[str, Any]:
        """P4：兴趣/习惯趋势候选（不升格事实）。"""
        from cognitive_memory.cognition.persistence import scan_persistence_patterns

        return scan_persistence_patterns(
            service,
            limit_obs=body.limit_obs,
            min_days=body.min_days,
            min_count=body.min_count,
        )

    @app.post(f"{pref}/reevaluate")
    def reevaluate(body: ReevaluateIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.reevaluate import run_reevaluation

        return run_reevaluation(
            service,
            dry_run=body.dry_run,
            apply_l2=body.apply_l2,
            limit=body.limit,
        )

    @app.post(f"{pref}/patterns/scan")
    def patterns_scan(body: PatternScanIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.persistence import scan_persistence_patterns

        return scan_persistence_patterns(
            service,
            limit_obs=body.limit_obs,
            min_days=body.min_days,
            min_count=body.min_count,
        )

    # ---- Mnemosyne emotion (shadow by default) ----
    @app.post(f"{pref}/emotion/extract")
    def emotion_extract(body: EmotionExtractIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.emotion_extract import extract_emotion_for_observation

        return extract_emotion_for_observation(
            service,
            body.observation_id,
            shadow_only=body.shadow_only,
            write_enabled=body.write_enabled,
            min_confidence=body.min_confidence,
        )

    @app.get(f"{pref}/emotion/candidates")
    def emotion_candidates(
        limit: int = 40,
        written: str | None = "false",
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        written_flag: bool | None
        if written is None or str(written).strip().lower() in ("", "any", "all"):
            written_flag = None
        elif str(written).strip().lower() in ("1", "true", "yes"):
            written_flag = True
        else:
            written_flag = False
        items = service.list_emotion_candidates(limit=limit, written=written_flag)
        return {"ok": True, "items": items, "count": len(items)}

    @app.post(f"{pref}/emotion/patterns/scan")
    def emotion_patterns_scan(
        body: EmotionPatternScanIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.emotion_patterns import scan_emotion_behavior_patterns
        from cognitive_memory.domain.models import ObservationIn, SourceKind

        pack = scan_emotion_behavior_patterns(
            service,
            limit_obs=body.limit_obs,
            min_days=body.min_days,
            min_count=body.min_count,
        )
        if body.persist_summary and pack.get("pattern_candidates"):
            lines = ["【桌宠梳理·情绪行为模式候选】仅趋势，非已确认因果"]
            for c in (pack.get("pattern_candidates") or [])[:10]:
                lines.append(
                    f"- {c.get('emotion')}→{c.get('behavior')} "
                    f"days={c.get('day_count')} count={c.get('count')}"
                )
            service.capture_observation(
                ObservationIn(
                    source_kind=SourceKind.SYSTEM,
                    content="\n".join(lines),
                    producer="mnemosyne.pattern_scan",
                    metadata={"mnemosyne_pattern_scan": True, "count": pack.get("count")},
                )
            )
        return pack

    # ---- Mnemosyne 2.0：Cognitive Schema + Capability Gate ----
    @app.post(f"{pref}/schemas/discover")
    def schemas_discover(body: SchemaDiscoverIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_discovery import discover_schema_candidates

        return discover_schema_candidates(
            service,
            limit_memories=body.limit_memories,
            min_cluster=body.min_cluster,
            min_similarity=body.min_similarity,
            persist=body.persist,
        )

    # Explicit subset compatibility: native grants and object checks still apply.
    @app.post(f"{pref}/compat/mem0/add")
    def compat_add(body: dict[str, Any], access: AccessContext = Depends(
        make_access_dep(permission="memory.write",resource="compat.add")
    )) -> dict[str, Any]:
        from cognitive_memory.migration.compat_gateway import CompatGateway
        return CompatGateway(service=service).add(
            str(body.get("content") or body.get("memory") or ""),
            bank_id=str(body.get("bank_id") or "personal"),
            metadata=body.get("metadata"),idempotency_key=body.get("idempotency_key"),
        )

    @app.post(f"{pref}/compat/mem0/search")
    def compat_search(body: dict[str, Any], access: AccessContext = Depends(
        make_access_dep(permission="memory.read",resource="compat.search")
    )) -> dict[str, Any]:
        from cognitive_memory.migration.compat_gateway import CompatGateway
        return CompatGateway(service=service).search(
            str(body.get("query") or ""),bank_id="personal" if body.get("bank_id") is None else str(body["bank_id"]),
            limit=int(body.get("limit") or 10),
        )

    @app.get(f"{pref}/compat/mem0/{{memory_id}}")
    def compat_get(memory_id: str, access: AccessContext = Depends(
        make_access_dep(permission="memory.read",resource="compat.get")
    )) -> dict[str, Any]:
        from cognitive_memory.migration.compat_gateway import CompatGateway
        return CompatGateway(service=service).get(memory_id)

    @app.delete(f"{pref}/compat/mem0/{{memory_id}}")
    def compat_delete(memory_id: str, hard: bool = False, access: AccessContext = Depends(
        make_access_dep(permission="memory.write",resource="compat.delete")
    )) -> dict[str, Any]:
        if hard:
            raise HTTPException(status_code=501,detail={"code":"unsupported_delete_semantics"})
        from cognitive_memory.migration.compat_gateway import CompatGateway
        return CompatGateway(service=service).delete(memory_id)

    # ---- P2 Claim vertical slice ----
    def claim_mutation(fn):
        @wraps(fn)
        def wrapped(*args,**kwargs):
            from cognitive_memory.governance.access import recheck_write_access
            with service.db.transaction():
                recheck_write_access(service.db,kwargs["access"])
                return fn(*args,**kwargs)
        return wrapped

    def _claim_store():
        from cognitive_memory.claims.store import ClaimStore

        if not hasattr(app.state, "claim_store"):
            app.state.claim_store = ClaimStore(service.db)
        return app.state.claim_store

    @app.post(f"{pref}/claims/parse")
    def claims_parse(
        body: ClaimParseIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="claims.parse")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.claims.parser import parse_memory_text

        _ = access
        parsed = parse_memory_text(body.text)
        return {
            "ok": True,
            "ast": parsed.ast.model_dump(mode="json"),
            "confidence": parsed.confidence,
            "notes": parsed.notes,
            "persisted": False,
            "note": "parse_only_never_verified",
        }

    @app.post(f"{pref}/claims/propose")
    @claim_mutation
    def claims_propose(
        body: ClaimProposeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.propose")
        ),
    ) -> dict[str, Any]:
        sec = access.to_security_context(default_bank=body.bank_id)
        if not sec.allows_bank(body.bank_id) and not access.is_node_admin:
            raise HTTPException(
                status_code=403,
                detail={"code": "bank_denied", "message": "claim bank not granted"},
            )
        return _claim_store().propose_from_text(
            body.text,
            bank_id=body.bank_id,
            source_memory_id=body.source_memory_id,
            persist_unresolved=body.persist_unresolved,
            validity_from=body.validity_from,
            validity_to=body.validity_to,
        )

    @app.get(f"{pref}/claims/{{claim_id}}")
    def claims_get(
        claim_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="claims.get")
        ),
    ) -> dict[str, Any]:
        # Peek bank without visibility first (node-only internal); then re-get with principal
        from cognitive_memory.security.disclosure import opaque_not_found

        raw = _claim_store().get(claim_id, follow_redirect=False, principal=None)
        if not raw:
            # Same opaque body as visibility DENY (no existence distinction).
            raise HTTPException(status_code=404, detail=opaque_not_found(resource="claim"))
        bank = str(raw.get("bank_id") or "personal")
        if access.is_node_admin:
            # Node admin still evaluated against default personal unless grants list banks
            principal = access.to_security_context(default_bank=bank)
            # Node admin may read any bank
            principal.authorized_grants = list(
                set(principal.authorized_grants or []) | {f"bank:{bank}"}
            )
            principal.bank_id = bank
        else:
            # Agent principal bank MUST come from grant, never from object bank
            # (object-bank-as-default would leak cross-bank existence).
            agent_primary = (access.banks or ["personal"])[0]
            principal = access.to_security_context(default_bank=agent_primary)
        pack = _claim_store().get(claim_id, principal=principal)
        if not pack:
            raise HTTPException(status_code=404, detail=opaque_not_found(resource="claim"))
        return {"ok": True, "claim": pack}

    @app.post(f"{pref}/claims/{{claim_id}}/transition")
    @claim_mutation
    def claims_transition(
        claim_id: str,
        body: ClaimTransitionIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.transition")
        ),
    ) -> dict[str, Any]:
        result = _claim_store().transition(
            claim_id,
            body.target_status,
            expected_version=body.expected_version,
            reason=body.reason,
            evidence_refs=body.evidence_refs,
            actor=access.actor_id if not access.is_node_admin else (body.actor or access.actor_id),
            replacement_claim_id=body.replacement_claim_id,
            confidence=body.confidence,
        )
        if not result.get("ok") and result.get("detail") == "version_conflict":
            raise HTTPException(status_code=409, detail=result)
        return result

    @app.get(f"{pref}/claims/{{claim_id}}/as-of")
    def claim_as_of(claim_id: str, at: str,
                    access: AccessContext = Depends(make_access_dep(permission="memory.read",resource="claims.as_of"))):
        result=_claim_store().as_of(claim_id,at,
            principal=None if access.is_node_admin else access.to_security_context())
        if result is None:
            from cognitive_memory.security.disclosure import opaque_not_found
            raise HTTPException(status_code=404,detail=opaque_not_found(resource="claim"))
        return result

    @app.post(f"{pref}/claims/{{claim_id}}/replay")
    def claim_replay(claim_id: str, _: None = Depends(require_token)):
        return _claim_store().replay(claim_id)

    @app.post(f"{pref}/claims/{{claim_id}}/supersede")
    @claim_mutation
    def claims_supersede(
        claim_id: str,
        body: ClaimSupersedeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.supersede")
        ),
    ) -> dict[str, Any]:
        return _claim_store().supersede(
            claim_id,
            body.replacement_claim_id,
            reason=body.reason,
            evidence_refs=body.evidence_refs,
            actor=access.actor_id if not access.is_node_admin else (body.actor or access.actor_id),
            confidence=body.confidence,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/retract")
    @claim_mutation
    def claims_retract(
        claim_id: str,
        body: ClaimRetractIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.retract")
        ),
    ) -> dict[str, Any]:
        return _claim_store().retract(
            claim_id,
            reason=body.reason,
            evidence_refs=body.evidence_refs,
            actor=access.actor_id if not access.is_node_admin else (body.actor or access.actor_id),
            confidence=body.confidence,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/expire")
    @claim_mutation
    def claims_expire(
        claim_id: str,
        body: ClaimExpireIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.expire")
        ),
    ) -> dict[str, Any]:
        return _claim_store().expire(
            claim_id,
            reason=body.reason,
            evidence_refs=body.evidence_refs,
            actor=access.actor_id if not access.is_node_admin else (body.actor or access.actor_id),
            confidence=body.confidence,
        )

    @app.get(f"{pref}/claims/{{claim_id}}/decisions")
    def claims_decisions(
        claim_id: str,
        limit: int = 50,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="claims.decisions")
        ),
    ) -> dict[str, Any]:
        raw = _claim_store().get(claim_id, follow_redirect=False, principal=None)
        if not raw:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "claim"}
            )
        bank = str(raw.get("bank_id") or "personal")
        principal = access.to_security_context(default_bank=bank)
        if access.is_node_admin:
            principal.authorized_grants = list(
                set(principal.authorized_grants or []) | {f"bank:{bank}"}
            )
            principal.bank_id = bank
        disclosed = _claim_store().get(claim_id, principal=principal)
        if not disclosed or "evidence_refs" in (disclosed.get("visibility") or {}).get("denied_fields",[]):
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "claim"}
            )
        items = _claim_store().list_decisions(claim_id, limit=limit)
        return {"ok": True, "claim_id": claim_id, "items": items, "count": len(items)}

    @app.post(f"{pref}/claims/{{claim_id}}/evidence")
    @claim_mutation
    def claims_evidence(
        claim_id: str,
        body: ClaimEvidenceIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.evidence")
        ),
    ) -> dict[str, Any]:
        _ = access
        return _claim_store().attach_evidence(
            claim_id,
            body.evidence_ref,
            role=body.role,
            independent=body.independent,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/redirect")
    def claims_redirect(
        claim_id: str, request: Request,
        body: ClaimRedirectIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.redirect")
        ),
    ) -> dict[str, Any]:
        return http_permits.apply(
            service, request, "claim.redirect", claim_id, body.model_dump(),
            lambda _: _claim_store().redirect(claim_id, body.target_id, reason=body.reason),
            access=access,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/merge")
    def claims_merge(
        claim_id: str, request: Request,
        body: ClaimMergeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.merge")
        ),
    ) -> dict[str, Any]:
        return http_permits.apply(
            service, request, "claim.merge", claim_id, body.model_dump(),
            lambda _: _claim_store().merge(claim_id, body.target_id, reason=body.reason, move_evidence=body.move_evidence),
            access=access,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/split")
    def claims_split(
        claim_id: str, request: Request,
        body: ClaimSplitIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.split")
        ),
    ) -> dict[str, Any]:
        return http_permits.apply(
            service, request, "claim.split", claim_id, body.model_dump(),
            lambda _: _claim_store().split(claim_id, body.parts, reason=body.reason, bank_id=body.bank_id),
            access=access,
        )

    @app.post(f"{pref}/claims/{{claim_id}}/relations")
    def claims_relations(
        claim_id: str,
        body: ClaimRelateIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="claims.relations")
        ),
    ) -> dict[str, Any]:
        _ = access
        return _claim_store().relate(claim_id, body.other_id)

    @app.post(f"{pref}/fault/pipeline")
    def fault_pipeline(
        request: Request, body: FaultPipelineIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="fault.pipeline")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.fault.pipeline import run_fault_pipeline

        if not body.apply_tombstone_repair:
            return run_fault_pipeline(service.db, claim_id=body.claim_id, run_regression=body.run_regression)

        return http_permits.apply(
            service, request, "fault.repair", body.claim_id, {"run_regression": body.run_regression},
            lambda _: run_fault_pipeline(
                service.db, claim_id=body.claim_id, auto_repair=True, run_regression=body.run_regression
            ), access=access,
        )

    def _fault_store():
        from cognitive_memory.fault.store import FaultStore

        if not hasattr(app.state, "fault_store"):
            app.state.fault_store = FaultStore(service.db)
        return app.state.fault_store

    @app.get(f"{pref}/fault-cases")
    def fault_cases_list(
        limit: int = 40,
        status: str | None = None,
        _: None = Depends(make_access_dep(permission="memory.read", resource="fault.cases")),
    ) -> dict[str, Any]:
        items = _fault_store().list(limit=limit, status=status)
        return {"ok": True, "items": items, "count": len(items), "note": "open_is_not_repaired"}

    @app.post(f"{pref}/fault-cases")
    def fault_cases_create(
        body: FaultCaseIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="fault.cases.write")
        ),
    ) -> dict[str, Any]:
        _ = access
        code = str(body.invariant_code or "").strip()
        if not code:
            raise HTTPException(status_code=422, detail={"code": "invariant_code_required"})
        case = _fault_store().create(
            invariant_code=code,
            subject_refs=list(body.subject_refs or []),
            detail=dict(body.detail or {}),
        )
        return {"ok": True, "fault": case, "note": "created_open_pipeline_not_run"}

    @app.post(f"{pref}/claims/{{claim_id}}/verify")
    def claims_verify(
        claim_id: str, request: Request,
        body: ClaimVerifyIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="claims.verify")
        ),
    ) -> dict[str, Any]:
        return http_permits.apply(service, request, "claim.verify", claim_id, body.model_dump(),
            lambda actor: _claim_store().submit_verified(
                claim_id, evidence_refs=body.evidence_refs, actor=actor, authorized=True,
                evidence_still_valid=body.evidence_still_valid,
                principal=None if access.is_node_admin else access.to_security_context(),
                expected_version=body.expected_version,
            ), access=access)

    @app.post(f"{pref}/claims/semantic-suggest")
    def claims_semantic_suggest(
        body: dict[str, Any],
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="claims.semantic_suggest")
        ),
    ) -> dict[str, Any]:
        _ = access
        return _claim_store().semantic_suggest(
            str(body.get("query") or ""),
            bank_id=str(body.get("bank_id") or "personal"),
            limit=int(body.get("limit") or 5),
            min_score=float(body.get("min_score") or 0.35),
        )

    # ---- P4 Truth Maintenance ----
    @app.post(f"{pref}/tms/justifications")
    def tms_add_justification(
        body: TmsJustificationIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="tms.justification")
        ),
    ) -> dict[str, Any]:
        return _claim_store().tms.add_and_persist(
            body.conclusion_id,
            body.premises,
            kind=body.kind,
            reason=body.reason,
            actor=access.actor_id if not access.is_node_admin else (body.actor or access.actor_id),
        )

    @app.post(f"{pref}/tms/propagate")
    def tms_propagate(
        body: TmsPropagateIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="tms.propagate")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.tms.authorize import TmsAuthzError

        try:
            return _claim_store().tms.propagate_for_access(
                access,
                list(body.seed_ids),
                home_bank_id=body.home_bank_id,
                authz_revision=body.authz_revision,
                max_nodes=int(body.max_nodes),
                max_depth=int(body.max_depth),
            )
        except TmsAuthzError as exc:
            raise HTTPException(
                status_code=exc.status,
                detail={"code": exc.code},
            ) from exc

    @app.get(f"{pref}/tms/belief/{{node_id}}")
    def tms_belief(
        node_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="tms.belief")
        ),
    ) -> dict[str, Any]:
        tms = _claim_store().tms
        bel = tms.projected_for_access(node_id, access)
        if access.is_node_admin:
            impact = tms.engine.impact(node_id)
        else:
            impact = {"ok": True, "affected": [], "count": 0, "note": "impact_hidden_non_admin"}
        return {"ok": True, "belief": bel.model_dump(mode="json"), "impact": impact}

    # ---- P5 Experience / Strategy ----
    @app.post(f"{pref}/experiences")
    def experience_create(
        body: ExperienceCreateIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="experience.create")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.experience_store import ExperienceStore
        from cognitive_memory.metacognition.store import MetacogStore

        _ = access
        legacy = ExperienceStore(service.db).create(
            context=body.context,
            action=body.action,
            outcome=body.outcome,
            memory_ids=body.memory_ids,
            claim_ids=body.claim_ids,
            reward=body.reward,
            bank_id=body.bank_id,
            source=body.source,
        )
        ctx = dict(body.context or {})
        goal = body.goal or str(ctx.get("goal") or "")
        from cognitive_memory.metacognition.online import stamp_experience, working_set

        mstore = MetacogStore(service.db)
        stamped = stamp_experience(
            {
                "goal": goal,
                "request_id": body.request_id,
                "session_id": body.session_id,
                "principal_id": body.principal_id or access.actor_id,
                "bank_id": body.bank_id,
                "scope": body.scope or "unknown",
                "memory_snapshot_id": body.memory_snapshot_id,
                "strategy_snapshot_id": body.strategy_snapshot_id,
                "self_model_snapshot_id": body.self_model_snapshot_id,
                "selected_strategy_ids": body.selected_strategy_ids,
            },
            working_set(mstore, bank_id=body.bank_id or "personal"),
        )
        stamped.update(
            {
                "context_refs": body.memory_ids,
                "evidence_refs": body.evidence_refs or body.claim_ids,
                "tool_calls": body.tool_calls,
                "actions": [body.action] if body.action else [],
                "result": body.outcome,
                "outcome_status": body.outcome_status or "unknown",
            }
        )
        meta = mstore.create_experience(stamped, actor=access.actor_id)
        return {
            **legacy,
            "experience": meta.get("experience"),
            "governed_id": (meta.get("experience") or {}).get("id"),
            "legacy_id": legacy.get("id"),
            "note": "Experience is a record, not fact certification; dual-written to governed store",
        }

    @app.get(f"{pref}/experiences")
    def experience_list(
        bank_id: str | None = None,
        limit: int = 50,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="experience.list")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.experience_store import ExperienceStore

        _ = access
        items = ExperienceStore(service.db).list(
            bank_id=bank_id if access.is_node_admin else (bank_id or "personal"), limit=limit)
        from cognitive_memory.metacognition.store import MetacogStore

        meta = MetacogStore(service.db).list_experiences(
            bank_id=bank_id if access.is_node_admin else (bank_id or "personal"), limit=limit)
        return {"ok": True, "items": meta + items, "count": len(meta) + len(items)}

    @app.post(f"{pref}/strategies")
    def strategy_propose(
        body: StrategyProposeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="strategy.propose")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        return StrategyStore(service.db).propose(
            body.name,
            description=body.description,
            scope=body.scope,
            status=body.status,
        )

    @app.get(f"{pref}/strategies")
    def strategy_list(
        status: str | None = None,
        limit: int = 50,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="strategy.list")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        items = StrategyStore(service.db).list(status=status, limit=limit)
        return {"ok": True, "items": items, "count": len(items)}

    @app.get(f"{pref}/strategies/{{strategy_id}}")
    def strategy_get(
        strategy_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="strategy.get")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        row = StrategyStore(service.db).get(strategy_id)
        if not row:
            raise HTTPException(status_code=404, detail="strategy_not_found")
        return {"ok": True, "strategy": row}

    @app.post(f"{pref}/strategies/{{strategy_id}}/log")
    def strategy_log(
        strategy_id: str,
        body: StrategyLogIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="strategy.log")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        return StrategyStore(service.db).log(
            strategy_id,
            experience_id=body.experience_id,
            decision=body.decision,
            outcome=body.outcome,
            propensity=body.propensity,
            overlap=body.overlap,
            detail=body.detail,
        )

    @app.post(f"{pref}/strategies/{{strategy_id}}/activate")
    def strategy_activate(
        strategy_id: str, request: Request,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="strategy.activate")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        return http_permits.apply(service, request, "strategy.activate", strategy_id, {},
            lambda _: StrategyStore(service.db).activate(strategy_id), access=access)

    @app.post(f"{pref}/strategies/{{strategy_id}}/retire")
    def strategy_retire(
        strategy_id: str, request: Request,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="strategy.retire")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        return http_permits.apply(service, request, "strategy.retire", strategy_id, {},
            lambda _: StrategyStore(service.db).retire(strategy_id), access=access)

    @app.post(f"{pref}/strategies/propensity")
    def strategy_propensity(
        body: StrategyPropensityIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="strategy.propensity")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.experience_store import ExperienceStore
        from cognitive_memory.strategy.propensity import compute_propensity
        from cognitive_memory.strategy.strategy_store import StrategyStore

        _ = access
        scope = dict(body.scope or {})
        if body.strategy_id:
            strat = StrategyStore(service.db).get(body.strategy_id)
            if not strat:
                return {"ok": False, "detail": "strategy_not_found"}
            if not scope:
                scope = dict(strat.get("scope") or {})
        store = ExperienceStore(service.db)
        exps: list[dict[str, Any]] = []
        if body.experience_ids:
            for eid in body.experience_ids:
                row = store.get(eid)
                if row:
                    exps.append(row)
        else:
            exps = store.list(limit=100)
        prop = compute_propensity(exps, strategy_scope=scope)
        return {"ok": True, "strategy_id": body.strategy_id, "propensity": prop}

    @app.post(f"{pref}/strategies/offline-eval")
    def strategy_offline_eval(
        body: StrategyOfflineEvalIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="strategy.offline_eval")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.offline_eval import run_offline_eval

        _ = access
        return run_offline_eval(
            service.db,
            body.strategy_id,
            persist_propensity=body.persist_propensity,
            log_result=body.log_result,
        )

    @app.post(f"{pref}/meta/tasks")
    def meta_task_create(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.strategy.task_queue import MetaTaskQueue
        try:
            return MetaTaskQueue(service.db).submit(**body)
        except (ValueError,TypeError) as exc:
            raise HTTPException(status_code=422,detail=str(exc))

    @app.get(f"{pref}/meta/tasks/{{task_id}}")
    def meta_task_get(task_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.strategy.task_queue import MetaTaskQueue
        result=MetaTaskQueue(service.db).get(task_id)
        if result is None:
            raise HTTPException(status_code=404,detail={"code":"not_found"})
        return result

    @app.post(f"{pref}/meta/schedule")
    def meta_schedule(
        body: MetaControllerIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="meta.schedule")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.strategy.metacontroller import schedule

        _ = access
        return schedule(
            service.db,
            action=body.action,
            strategy_id=body.strategy_id,
            ab_experiment=bool(body.ab_experiment),
        )

    @app.post(f"{pref}/ab/assign")
    def ab_assign(
        body: AbAssignIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="ab.assign")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ab_experiment import assign_arm

        _ = access
        return assign_arm(
            service.db,
            body.experiment_id,
            subject_key=body.subject_key,
            context=body.context,
        )

    @app.post(f"{pref}/ab/outcome")
    def ab_outcome(
        body: AbOutcomeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="ab.outcome")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ab_experiment import record_outcome

        _ = access
        return record_outcome(
            service.db,
            body.exposure_id,
            reward=body.reward,
            label=body.label,
            detail=body.detail,
        )

    @app.post(f"{pref}/ab/report")
    def ab_report(
        body: AbReportIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="ab.report")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.governance.ab_experiment import report

        _ = access
        return report(service.db, body.experiment_id, limit=body.limit)

    # ---- Knowledge (Claim/Schema/Strategy downstream) ----
    @app.post(f"{pref}/knowledge")
    def knowledge_propose(
        body: KnowledgeProposeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="knowledge.propose")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        payload = body.payload or {}
        if payload.get("external_bundle_id") or payload.get("source") == "external_bundle" or body.kind == "external_bundle":
            raise HTTPException(
                status_code=403,
                detail={"code": "external_bundle_not_knowledge", "message": "External Bundle cannot be promoted to Knowledge online"},
            )
        return KnowledgeStore(service.db).propose(
            kind=body.kind,
            name=body.name,
            description=body.description,
            claim_ids=body.claim_ids,
            schema_id=body.schema_id,
            strategy_id=body.strategy_id,
            payload=body.payload,
            scope=body.scope,
            security=body.security,
            status=body.status,
        )

    @app.get(f"{pref}/knowledge")
    def knowledge_list(
        kind: str | None = None,
        status: str | None = None,
        limit: int = 50,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="knowledge.list")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        items = KnowledgeStore(service.db).list(kind=kind, status=status, limit=limit)
        return {"ok": True, "items": items, "count": len(items)}

    @app.get(f"{pref}/knowledge/{{knowledge_id}}")
    def knowledge_get(
        knowledge_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="knowledge.get")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        row = KnowledgeStore(service.db).get(knowledge_id)
        if not row:
            raise HTTPException(status_code=404, detail="knowledge_not_found")
        return {"ok": True, "knowledge": row}

    @app.post(f"{pref}/knowledge/{{knowledge_id}}/status")
    def knowledge_status(
        knowledge_id: str, request: Request,
        body: KnowledgeStatusIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="knowledge.status")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        return http_permits.apply(service, request, "knowledge.status", knowledge_id, body.model_dump(),
            lambda _: KnowledgeStore(service.db).set_status(knowledge_id, body.status), access=access)

    @app.post(f"{pref}/knowledge/activate-eligible")
    def knowledge_activate_eligible(
        body: dict[str, Any] = Body(default_factory=dict),
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="knowledge.activate_eligible")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        if not access.is_node_admin:
            raise HTTPException(status_code=403, detail="node_admin_required")
        if body.get("confirm"):
            return {"ok":False,"detail":"target_scoped_permits_required"}
        return KnowledgeStore(service.db).activate_eligible(confirm=False)

    @app.post(f"{pref}/knowledge/batch-from-memories")
    def knowledge_batch_from_memories(
        body: dict[str, Any] = Body(default_factory=dict),
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="knowledge.batch_from_memories")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.upgrade import batch_from_memories

        _ = access
        if not access.is_node_admin:
            raise HTTPException(status_code=403, detail="node_admin_required")
        return batch_from_memories(
            service.db,
            types=list(body.get("types") or ["episodic", "working"]),
            after_id=str(body.get("after_id") or body.get("cursor") or ""),
            limit=int(body.get("limit") or 200),
            confirm=bool(body.get("confirm")),
        )

    @app.post(f"{pref}/knowledge/from-schema")
    def knowledge_from_schema(
        body: KnowledgeFromSchemaIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="knowledge.from_schema")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.knowledge.store import KnowledgeStore

        _ = access
        return KnowledgeStore(service.db).from_schema(
            body.schema_id,
            name=body.name,
            as_pattern=body.as_pattern,
            payload=body.payload,
        )

    @app.get(f"{pref}/schemas")
    def schemas_list(
        limit: int = 40,
        state: str | None = None,
        schema_type: str | None = None,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        items = service.list_cognitive_schemas(
            limit=limit, state=state, schema_type=schema_type
        )
        return {"ok": True, "items": items, "count": len(items)}

    @app.post(f"{pref}/schemas/plans")
    def schemas_plans_create(
        body: CognitiveChangePlanIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        pid = service.store_cognitive_change_plan(
            {
                "operation": body.operation,
                "targetSchemaIds": body.target_schema_ids,
                "evidenceRefs": body.evidence_refs,
                "expectedImpact": body.expected_impact,
                "risk_level": body.risk_level,
                "approval_required": body.approval_required,
                "status": "PROPOSED",
                "reason": body.reason,
            }
        )
        return {"ok": True, "id": pid, "plan": service.get_cognitive_change_plan(pid)}

    @app.get(f"{pref}/schemas/plans")
    def schemas_plans_list(
        limit: int = 40,
        status: str | None = None,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        items = service.list_cognitive_change_plans(limit=limit, status=status)
        return {"ok": True, "items": items, "count": len(items)}

    @app.post(f"{pref}/schemas/plans/{{plan_id}}/apply")
    def schemas_plans_apply(
        plan_id: str, request: Request,
        body: CognitiveChangePlanApplyIn,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_ops import apply_cognitive_change_plan

        if not body.confirm or body.preview:
            return apply_cognitive_change_plan(service, plan_id, confirm=False, preview=True)
        return http_permits.apply(service, request, "schema.apply", plan_id, {},
            lambda _: apply_cognitive_change_plan(service, plan_id, confirm=True))

    @app.get(f"{pref}/schemas/{{schema_id}}")
    def schemas_get(schema_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        sch = service.get_cognitive_schema(schema_id)
        if not sch:
            raise HTTPException(
                status_code=404, detail={"code": "not_found", "message": "schema"}
            )
        return sch

    @app.post(f"{pref}/schemas/{{schema_id}}/assimilate")
    def schemas_assimilate(
        schema_id: str,
        body: SchemaAssimilateIn,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_ops import assimilate_schema

        if body.confirm and not body.preview:
            raise HTTPException(409, detail={"code": "scoped_schema_plan_required"})
        return assimilate_schema(
            service,
            schema_id,
            memory_ids=body.memory_ids,
            note=body.note,
            confirm=bool(body.confirm),
            preview=bool(body.preview),
        )

    @app.post(f"{pref}/schemas/{{schema_id}}/split")
    def schemas_split(
        schema_id: str,
        body: dict[str, Any],
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_network import split_schema

        if body.get("confirm") and not body.get("preview"):
            raise HTTPException(409, detail={"code": "scoped_schema_plan_required"})
        return split_schema(
            service,
            schema_id,
            child_specs=list(body.get("child_specs") or []),
            note=str(body.get("note") or ""),
            confirm=bool(body.get("confirm")),
            preview=bool(body.get("preview")),
        )

    @app.post(f"{pref}/schemas/merge")
    def schemas_merge(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_network import merge_schemas

        if body.get("confirm") and not body.get("preview"):
            raise HTTPException(409, detail={"code": "scoped_schema_plan_required"})
        return merge_schemas(
            service,
            list(body.get("schema_ids") or []),
            name=body.get("name"),
            note=str(body.get("note") or ""),
            confirm=bool(body.get("confirm")),
            preview=bool(body.get("preview")),
        )

    @app.get(f"{pref}/schemas/{{schema_id}}/impact")
    def schemas_impact(schema_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_network import impact_of_schema

        return impact_of_schema(service, schema_id)

    @app.post(f"{pref}/schemas/{{schema_id}}/accommodate")
    def schemas_accommodate(
        schema_id: str,
        body: SchemaAccommodateIn,
        _: None = Depends(require_token),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.schema_ops import accommodate_schema

        if body.confirm and not body.preview:
            raise HTTPException(409, detail={"code": "scoped_schema_plan_required"})
        return accommodate_schema(
            service,
            schema_id,
            memory_ids=body.memory_ids,
            counter_note=body.counter_note,
            propose_split=body.propose_split,
            confirm=bool(body.confirm),
            preview=bool(body.preview),
        )

    @app.post(f"{pref}/metacognition/reflect")
    def metacognition_reflect(
        body: ReflectionIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.metacognition import reflect

        return reflect(
            service,
            judgment=body.judgment,
            schema_ids=body.schema_ids,
            memory_ids=body.memory_ids,
        )

    @app.get(f"{pref}/metacognition/impact/{{schema_id}}")
    def metacognition_impact(
        schema_id: str, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.metacognition import analyze_impact

        return analyze_impact(service, schema_id)

    @app.get(f"{pref}/capabilities")
    def capabilities_list(_: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.capability_gate import list_capabilities

        items = list_capabilities(service.db)
        return {"ok": True, "items": items, "count": len(items)}

    @app.post(f"{pref}/capabilities/check")
    def capabilities_check(
        body: CapabilityCheckIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.governance.capability_gate import check_capability

        return check_capability(service.db, body.capability)

    @app.post(f"{pref}/capabilities/set")
    def capabilities_set(
        body: CapabilitySetIn, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        """外部治理专用；不向 Agent 工具暴露。"""
        from cognitive_memory.governance.capability_gate import set_capability_level

        return set_capability_level(
            service.db,
            body.capability,
            level=body.level,
            enabled=body.enabled,
            actor=body.actor or "external_governance",
        )

    @app.post(f"{pref}/rl/train")
    def rl_train(body: dict[str, Any] | None = None, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.policy import PolicyDeniedError, assert_allow_train
        from cognitive_memory.governance.reinforcement_learning import run_offline_training

        req = dict(body or {})
        # 样本可带 metadata.policy；未显式允许 train 则拒绝（字段≠默认可训）
        samples = req.get("samples") if isinstance(req.get("samples"), list) else []
        if not samples and isinstance(req.get("metadata"), dict):
            samples = [{"metadata": req["metadata"]}]
        if not samples:
            # 无样本时仍走 Gate；策略层要求至少声明 allow_train 意图
            samples = [{"metadata": {"policy": {"allow_train": False}}}]
        try:
            for sample in samples:
                meta = sample.get("metadata") if isinstance(sample, dict) else None
                assert_allow_train(meta if isinstance(meta, dict) else {})
        except PolicyDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail={"code": exc.code, "message": str(exc), "policy": exc.policy},
            ) from exc
        return run_offline_training(service.db, req)

    @app.post(f"{pref}/rl/deploy")
    def rl_deploy(policy_id: str = "default", _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.reinforcement_learning import deploy_policy

        return deploy_policy(service.db, policy_id)

    @app.post(f"{pref}/value/analyze")
    def value_analyze(body: ValueAnalyzeIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.value_system import analyze_value_conflict_basic

        return analyze_value_conflict_basic(
            body.intent,
            stakeholders=body.stakeholders,
            proposed_action=body.proposed_action,
        )

    @app.post(f"{pref}/value/advanced")
    def value_advanced(
        body: dict[str, Any] | None = None, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        from cognitive_memory.governance.value_system import run_advanced_value_evaluation

        return run_advanced_value_evaluation(service.db, dict(body or {}))

    @app.post(f"{pref}/value/adapt")
    def value_adapt(body: ValueAdaptIn, _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.governance.value_system import adapt_value_model

        patch = dict(body.patch or {})
        patch["_actor"] = body.actor
        return adapt_value_model(service.db, patch)

    # --- D8 Component Manager（本地源；安装 ≠ 授权）---
    from pathlib import Path as _Path

    from cognitive_memory.components.manager import ComponentManager
    from cognitive_memory.components.profiles import get_profile, list_profiles

    _comp_root = _Path(service.db.path).resolve().parent.parent
    app.state.components = ComponentManager(_comp_root)

    def _components() -> ComponentManager:
        return app.state.components

    @app.get(f"{pref}/components")
    def components_list(_: None = Depends(require_token)) -> dict[str, Any]:
        return {"items": _components().list()}

    @app.get(f"{pref}/components/profiles")
    def components_profiles(_: None = Depends(require_token)) -> dict[str, Any]:
        return {"profiles": list_profiles()}

    @app.get(f"{pref}/components/profiles/{{profile_id}}")
    def components_profile(profile_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        p = get_profile(profile_id)
        if not p:
            raise HTTPException(status_code=404, detail={"code": "profile_not_found"})
        return p

    @app.post(f"{pref}/components/inspect")
    def components_inspect(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        return _components().inspect(str(body.get("source") or ""))

    @app.post(f"{pref}/components/resolve")
    def components_resolve(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        return _components().resolve(str(body.get("source") or ""))

    @app.post(f"{pref}/components/install")
    def components_install(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        result = _components().install(
            str(body.get("source") or ""),
            force=bool(body.get("force")),
            skip_resolve=bool(body.get("skip_resolve")),
            authorize=bool(body.get("authorize")),
        )
        if result.get("ok"):
            result["domain_pack_registration"] = _components().apply_pending_domain_packs(service)
        return result

    @app.post(f"{pref}/domains/register")
    def domains_register(body: dict[str, Any], _: None = Depends(require_token)) -> dict[str, Any]:
        from cognitive_memory.domains.registrar import register_domain_pack
        if body.get("pack_path"):
            return register_domain_pack(service,str(body["pack_path"]),actor="node:admin")
        if isinstance(body.get("pack"),dict):
            return register_domain_pack(service,body["pack"],actor="node:admin")
        return {"ok":True,"applied":_components().apply_pending_domain_packs(service)}

    @app.get(f"{pref}/domains/{{domain_id}}")
    def domains_get(domain_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        schema=service.get_cognitive_schema(f"domain:{domain_id}")
        if not schema:
            raise HTTPException(status_code=404,detail={"code":"domain_not_found"})
        return schema

    @app.get(f"{pref}/components/{{component_id}}")
    def components_get(component_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        item = _components().get(component_id)
        if not item:
            raise HTTPException(status_code=404, detail={"code": "component_not_found"})
        return item

    @app.post(f"{pref}/components/{{component_id}}/configure")
    def components_configure(
        component_id: str, body: dict[str, Any], _: None = Depends(require_token)
    ) -> dict[str, Any]:
        return _components().configure(component_id, dict(body.get("config") or body))

    @app.post(f"{pref}/components/{{component_id}}/authorize")
    def components_authorize(component_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        return _components().authorize(component_id)

    @app.post(f"{pref}/components/{{component_id}}/enable")
    def components_enable(
        component_id: str, body: dict[str, Any] | None = None, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        body = body or {}
        return _components().enable(component_id, require_auth=bool(body.get("require_auth")))

    @app.post(f"{pref}/components/{{component_id}}/disable")
    def components_disable(component_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        return _components().disable(component_id)

    @app.get(f"{pref}/components/{{component_id}}/health")
    def components_health(component_id: str, _: None = Depends(require_token)) -> dict[str, Any]:
        return _components().health(component_id)

    @app.post(f"{pref}/components/{{component_id}}/remove")
    def components_remove(
        component_id: str, body: dict[str, Any] | None = None, _: None = Depends(require_token)
    ) -> dict[str, Any]:
        body = body or {}
        return _components().remove(component_id, purge=bool(body.get("purge", True)))

    @app.get(f"{pref}/node")
    def node_info(_: None = Depends(require_token)) -> dict[str, Any]:
        h = service.health()
        return {
            "ok": True,
            "service": h.get("service"),
            "version": h.get("version"),
            "mnemosyne_version": h.get("mnemosyne_version"),
            "authority_state": h.get("authority_state"),
            "api_prefix": pref,
            "auth": {
                "node_bearer": "ops_admin",
                "agent_headers": ["X-Agent-Id", "X-Agent-Token"],
                "hard_delete_capability": "MEMORY_HARD_DELETE",
            },
        }

    @app.get(f"{pref}/entities")
    def entities_list(
        limit: int = 50,
        access: AccessContext = Depends(make_access_dep(permission="memory.read", resource="entities.list")),
    ) -> dict[str, Any]:
        from cognitive_memory.domain.entity import list_entities

        items = list_entities(service.db, limit=limit)
        return {"items": items, "count": len(items), "actor": access.actor_id}

    @app.post(f"{pref}/entities")
    def entities_upsert(
        body: dict[str, Any],
        access: AccessContext = Depends(make_access_dep(permission="memory.write", resource="entities.upsert")),
    ) -> dict[str, Any]:
        from cognitive_memory.domain.entity import upsert_entity

        out = upsert_entity(
            service.db,
            entity_id=body.get("id"),
            kind=str(body.get("kind") or "concept"),
            name=str(body.get("name") or ""),
            metadata=dict(body.get("metadata") or {}),
        )
        out["actor"] = access.actor_id
        return out

    @app.get(f"{pref}/events/stream")
    def events_stream(
        request: Request,
        limit: int = 50,
        after: str | None = None,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="events.stream")
        ),
    ):
        """One-shot SSE snapshot ordered by (recorded_at, event_id).

        Not a Workspace subscription. The events table has no bank column,
        so agents are denied rather than shown another bank's payload.
        """
        _ = request
        if not access.is_node_admin:
            raise HTTPException(status_code=403, detail={"code": "node_admin_required"})
        import json as _json
        import time as _time

        bounded = max(1, min(200, int(limit)))
        try:
            with service.db.exclusive() as conn:
                if after:
                    cursor = conn.execute(
                        "SELECT recorded_at FROM events WHERE event_id=? AND event_type != 'agent.notice'",
                        (after,),
                    ).fetchone()
                    if cursor is None:
                        raise HTTPException(
                            status_code=404,
                            detail={"code": "event_cursor_unknown"},
                        )
                    cursor_time = str(cursor["recorded_at"])
                    rows = conn.execute(
                        """
                        SELECT event_id, event_type, payload_json, occurred_at, recorded_at
                        FROM events
                        WHERE event_type != 'agent.notice' AND (recorded_at > ?
                           OR (recorded_at = ? AND event_id > ?))
                        ORDER BY recorded_at ASC, event_id ASC
                        LIMIT ?
                        """,
                        (cursor_time, cursor_time, after, bounded),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT event_id, event_type, payload_json, occurred_at, recorded_at
                        FROM events
                        WHERE event_type != 'agent.notice'
                        ORDER BY recorded_at ASC, event_id ASC
                        LIMIT ?
                        """,
                        (bounded,),
                    ).fetchall()
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail={"code": "event_query_failed", "message": type(exc).__name__},
            ) from exc

        def _gen():
            for row in rows:
                try:
                    payload = _json.loads(row["payload_json"] or "{}")
                except Exception:
                    payload = {}
                recorded = row["recorded_at"]
                envelope = {
                    "event_id": row["event_id"],
                    "event_type": row["event_type"],
                    "payload": payload,
                    "created_at": recorded,
                    "recorded_at": recorded,
                    "occurred_at": row["occurred_at"],
                }
                yield f"event: memory\ndata: {_json.dumps(envelope, ensure_ascii=False)}\n\n"
            yield ": keepalive\n\n"
            _time.sleep(0.05)
            yield "event: done\ndata: {\"ok\": true}\n\n"

        return StreamingResponse(_gen(), media_type="text/event-stream")



    # Explicit bounded cognitive loops: node-admin control plane, not an agent
    # shortcut around per-object grants or schema deployment capabilities.
    def _loops():
        from cognitive_memory.cognition.loops import CognitiveLoops
        return CognitiveLoops(service)

    @app.post(f"{pref}/cognition/answers/select")
    def cognition_answers_select(
        body: AnswerSelectIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.answers.select")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.answer_selection import AnswerSelectionService

        principal = None if access.is_node_admin else access.to_security_context(
            default_bank=(access.banks or ["personal"])[0]
        )
        if (
            not access.is_node_admin
            and body.bank_id not in (access.banks or [])
        ):
            raise HTTPException(
                status_code=403,
                detail={"code": "bank_denied", "message": "answer bank not granted"},
            )
        result = AnswerSelectionService(service).select_answer(
            bank_id=body.bank_id,
            query=body.query,
            target=body.target,
            context=body.context,
            at=body.at,
            mode=body.mode,
            budget=body.budget,
            expected_source_revisions=body.expected_source_revisions,
            current_source_revisions=body.current_source_revisions,
            principal=principal,
        )
        result["_actor"] = access.actor_id
        return result

    def _session_ledger():
        from cognitive_memory.cognition.session_checkpoint import SessionLedger

        return SessionLedger(service.db)

    def _deny_bank(access: AccessContext, bank_id: str) -> None:
        if access.is_node_admin:
            return
        if bank_id not in (access.banks or []):
            raise HTTPException(
                status_code=403,
                detail={"code": "bank_denied", "message": "session bank not granted"},
            )

    @app.post(f"{pref}/cognition/sessions/messages")
    def cognition_session_message(
        body: SessionMessageIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.sessions.messages")
        ),
    ) -> dict[str, Any]:
        _deny_bank(access, body.bank_id)
        result = _session_ledger().record_message(
            session_id=body.session_id,
            bank_id=body.bank_id,
            role=body.role,
            content=body.content,
            message_id=body.message_id,
            producer=body.producer,
            metadata=body.metadata,
        )
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/sessions/deliveries")
    def cognition_session_delivery(
        body: SessionDeliveryIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.sessions.deliveries")
        ),
    ) -> dict[str, Any]:
        _deny_bank(access, body.bank_id)
        result = _session_ledger().record_delivery(
            session_id=body.session_id,
            bank_id=body.bank_id,
            card_id=body.card_id,
            payload=body.payload,
        )
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/sessions/checkpoints")
    def cognition_session_checkpoint_save(
        body: SessionCheckpointIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.sessions.checkpoints")
        ),
    ) -> dict[str, Any]:
        _deny_bank(access, body.bank_id)
        banks = None if access.is_node_admin else list(access.banks or [])
        result = _session_ledger().save_checkpoint(
            session_id=body.session_id,
            bank_id=body.bank_id,
            task_id=body.task_id,
            goal=body.goal,
            constraints=body.constraints,
            verified_progress=body.verified_progress,
            pending_questions=body.pending_questions,
            pending_external_operations=body.pending_external_operations,
            delivered_cards=body.delivered_cards,
            evidence_revisions=body.evidence_revisions,
            assistant_claims=body.assistant_claims,
            metadata=body.metadata,
            checkpoint_id=body.checkpoint_id,
            principal_banks=banks,
        )
        if not result.get("ok"):
            code = result.get("code") or result.get("detail")
            status = (
                403
                if code
                in {
                    "session_isolation",
                    "cross_bank_checkpoint_denied",
                    "bank_denied",
                    "bank_mismatch",
                }
                or result.get("detail") in {"bank_denied", "bank_mismatch", "session_mismatch"}
                else 400
            )
            raise HTTPException(status_code=status, detail=result)
        result["_actor"] = access.actor_id
        return result

    @app.get(f"{pref}/cognition/sessions/checkpoints/{{checkpoint_id}}")
    def cognition_session_checkpoint_get(
        checkpoint_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.sessions.checkpoints")
        ),
    ) -> dict[str, Any]:
        banks = None if access.is_node_admin else list(access.banks or [])
        result = _session_ledger().get_checkpoint(
            checkpoint_id, principal_banks=banks, reauthorize=True
        )
        if not result.get("ok"):
            code = result.get("code") or result.get("detail")
            status = 403 if code == "session_isolation" or result.get("detail") == "bank_denied" else 404
            raise HTTPException(status_code=status, detail=result)
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/sessions/checkpoints/resume")
    def cognition_session_checkpoint_resume(
        body: SessionResumeIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.sessions.resume")
        ),
    ) -> dict[str, Any]:
        banks = None if access.is_node_admin else list(access.banks or [])
        result = _session_ledger().resume_checkpoint(
            body.checkpoint_id,
            principal_banks=banks,
            confirm_blind_retry=body.confirm_blind_retry,
        )
        if not result.get("ok") and result.get("detail") in {"not_found", "bank_denied"}:
            status = 403 if result.get("detail") == "bank_denied" else 404
            raise HTTPException(status_code=status, detail=result)
        result["_actor"] = access.actor_id
        return result

    def _usage_ledger(limits: dict[str, Any] | None = None):
        from cognitive_memory.tracing.cost_ledger import UsageLedger

        cfg = dict(getattr(service, "call_budget_config", None) or {})
        if limits:
            cfg.update(limits)
        return UsageLedger(service.db, limits=cfg)

    @app.post(f"{pref}/cognition/usage/receipts")
    def cognition_usage_receipt(
        body: UsageReceiptIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.usage.receipts")
        ),
    ) -> dict[str, Any]:
        if body.provider == "u3_runtime":
            raise HTTPException(422, detail="reserved_usage_provider")
        ledger = _usage_ledger()
        if body.phase == "reserve":
            result = ledger.reserve(
                correlation_id=body.correlation_id,
                attempt=body.attempt,
                provider=body.provider,
                meter_scope=body.meter_scope,
                estimated_cost=body.estimated_cost,
                unit_key=body.unit_key,
                metadata=body.metadata,
            )
        else:
            result = ledger.record_receipt(
                correlation_id=body.correlation_id,
                attempt=body.attempt,
                provider=body.provider,
                meter_scope=body.meter_scope,
                amount=body.amount,
                measurement=body.measurement,
                success=body.success,
                unit_key=body.unit_key,
                metadata=body.metadata,
            )
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/usage/report")
    def cognition_usage_report(
        body: UsageReportIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.read", resource="cognition.usage.report")
        ),
    ) -> dict[str, Any]:
        result = _usage_ledger().cost_report(correlation_id=body.correlation_id)
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/sessions/consolidate")
    def cognition_session_consolidate(
        body: SessionConsolidateIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.sessions.consolidate")
        ),
    ) -> dict[str, Any]:
        from cognitive_memory.cognition.consolidate import (
            BACKGROUND_CONSOLIDATION_ENABLED,
            consolidate_session,
        )

        result = consolidate_session(
            session_id=body.session_id,
            atoms=body.atoms,
            allowed_input_ids=body.allowed_input_ids,
            topic=body.topic,
            foreground_preempt=body.foreground_preempt,
        )
        result["background_consolidation_enabled"] = BACKGROUND_CONSOLIDATION_ENABLED
        result["_actor"] = access.actor_id
        return result

    def _exec_store():
        from cognitive_memory.cognition.execution_receipts import ExecutionReceiptStore

        return ExecutionReceiptStore(service.db)

    @app.post(f"{pref}/cognition/executions/plan")
    def cognition_execution_plan(
        body: ExecutionPlanIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.executions.plan")
        ),
    ) -> dict[str, Any]:
        result = _exec_store().plan_action(
            actor=body.actor or access.actor_id,
            bank_id=body.bank_id,
            capability=body.capability,
            payload=body.payload,
            expected_state_version=body.expected_state_version,
            correlation_id=body.correlation_id,
            idempotency_key=body.idempotency_key,
        )
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/executions/{{proposal_id}}/save")
    def cognition_execution_save(
        proposal_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.executions.save")
        ),
    ) -> dict[str, Any]:
        result = _exec_store().save_config(proposal_id)
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/executions/{{proposal_id}}/adopt")
    def cognition_execution_adopt(
        proposal_id: str, request: Request,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.executions.adopt")
        ),
    ) -> dict[str, Any]:
        return http_permits.apply(service, request, "execution.adopt", proposal_id, {},
            lambda actor: {**_exec_store().adopt_runtime(proposal_id), "_actor": actor}, access=access)

    @app.post(f"{pref}/cognition/executions/{{proposal_id}}/confirm")
    def cognition_execution_confirm(
        proposal_id: str,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.executions.confirm")
        ),
    ) -> dict[str, Any]:
        result = _exec_store().confirm_execution(proposal_id)
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/executions/{{proposal_id}}/observe")
    def cognition_execution_observe(
        proposal_id: str,
        body: ExecutionObserveIn,
        access: AccessContext = Depends(
            make_access_dep(permission="memory.write", resource="cognition.executions.observe")
        ),
    ) -> dict[str, Any]:
        result = _exec_store().observe_effect(
            proposal_id, outcome=body.outcome, details=body.details
        )
        result["_actor"] = access.actor_id
        return result

    @app.post(f"{pref}/cognition/tasks/run")
    def cognitive_run(body: CognitiveTask, _: None = Depends(require_token)):
        return _loops().run(body)

    @app.post(f"{pref}/cognition/validation-suites")
    def cognitive_suite(body: ValidationSuite, _: None = Depends(require_token)):
        return _loops().register_suite(body)

    @app.post(f"{pref}/cognition/tasks/{{run_id}}/feedback")
    def cognitive_result(run_id: str, body: TaskFeedback, _: None = Depends(require_token)):
        return _loops().record_result(run_id, body)

    @app.post(f"{pref}/cognition/learning-updates")
    def cognitive_propose(body: LearningProposal, _: None = Depends(require_token)):
        return _loops().propose(body)

    @app.get(f"{pref}/cognition/learning-updates/{{update_id}}")
    def cognitive_update_get(update_id: str, _: None = Depends(require_token)):
        item = _loops().get_update(update_id)
        if not item:
            raise HTTPException(status_code=404, detail="not_found")
        return item

    @app.post(f"{pref}/cognition/learning-updates/{{update_id}}/evaluate")
    def cognitive_evaluate(update_id: str, _: None = Depends(require_token)):
        return _loops().evaluate(update_id)

    @app.post(f"{pref}/cognition/learning-updates/{{update_id}}/apply")
    def cognitive_apply(update_id: str, request: Request, confirm: bool = False, _: None = Depends(require_token)):
        if not confirm:
            return _loops().apply(update_id, confirm=False)
        return http_permits.apply(service, request, "learning.apply", update_id, {},
            lambda _: _loops().apply(update_id, confirm=True))

    @app.post(f"{pref}/cognition/learning-updates/{{update_id}}/rollback")
    def cognitive_rollback(update_id: str, request: Request, confirm: bool = False, _: None = Depends(require_token)):
        if not confirm:
            return _loops().rollback(update_id, confirm=False)
        return http_permits.apply(service, request, "learning.rollback", update_id, {},
            lambda _: _loops().rollback(update_id, confirm=True))

    @app.post(f"{pref}/cognition/profile-hypotheses")
    def cognitive_profile(body: ProfileHypothesis, _: None = Depends(require_token)):
        return _loops().record_profile(body)

    from cognitive_memory.autonomy.routes import register_autonomy_routes
    from cognitive_memory.evolution.routes import register_evolution_routes
    from cognitive_memory.media.routes import register_media_routes
    from cognitive_memory.metacognition.routes import register_metacog_routes
    from cognitive_memory.objects.routes import register_object_routes
    from cognitive_memory.scenario.routes import register_scenario_routes

    from cognitive_memory.cognition.http_routes import register_cognition_http_routes

    register_cognition_http_routes(app, service, pref)
    from cognitive_memory.events.peer import register_peer_routes
    register_peer_routes(app, service.db, pref)
    from cognitive_memory.cognition.u3_http import register_u3_routes
    register_u3_routes(app, service, pref, telemetry)
    from cognitive_memory.strategy.policy_http import register_policy_routes
    register_policy_routes(app, service, pref)
    register_metacog_routes(app, service, pref)
    register_object_routes(app, service, pref)
    register_scenario_routes(app, service, pref)
    register_media_routes(app, service, pref)
    register_autonomy_routes(app, service, pref)
    register_evolution_routes(app, service, pref)

    return app
