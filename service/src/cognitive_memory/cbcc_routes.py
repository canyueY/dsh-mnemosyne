# -*- coding: utf-8 -*-
"""CBCC dependency routes. These paths are new and do not replace /api/v1."""

from __future__ import annotations

from typing import Any

from fastapi import Body, FastAPI, Header, HTTPException

from cognitive_memory.cbcc_federation import (
    FederationError,
    evaluate_claim,
    get_dependency,
    get_evaluation,
    impact_preview,
    register_dependency,
)
from cognitive_memory.core.service import MemoryService


def _fail(exc: FederationError) -> HTTPException:
    status = 404 if exc.code == "not_found" else 403
    return HTTPException(status_code=status, detail={"code": exc.code})


def register_cbcc_routes(app: FastAPI, service: MemoryService) -> None:
    def actor(agent_id: str | None, agent_token: str | None, permission: str, bank: str) -> str:
        from cognitive_memory.identity.grants import AgentAccessError, require_agent_access

        try:
            grant = require_agent_access(
                service.db,
                agent_id or "",
                agent_token or "",
                permission=permission,
                bank=bank or None,
                resource="cbcc",
            )
        except AgentAccessError as exc:
            raise HTTPException(status_code=403, detail={"code": exc.code}) from exc
        _ = grant
        return str(agent_id or "")

    @app.post("/cbcc/dependencies")
    def create_dependency(
        body: dict[str, Any] = Body(default_factory=dict),
        x_agent_id: str | None = Header(default=None),
        x_agent_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        agent = actor(x_agent_id, x_agent_token, "memory.write", str(body.get("consumer_bank_id") or ""))
        try:
            return register_dependency(
                service.db,
                agent_id=agent,
                consumer_bank_id=str(body.get("consumer_bank_id") or ""),
                consumer_instance_id=str(body.get("consumer_instance_id") or ""),
                source_bank_id=str(body.get("source_bank_id") or ""),
                source_object_ref=str(body.get("source_object_ref") or ""),
                source_object_type=str(body.get("source_object_type") or ""),
                dependency_group_id=str(body.get("dependency_group_id") or ""),
                idempotency_key=str(body.get("idempotency_key") or ""),
            )
        except FederationError as exc:
            raise _fail(exc) from exc

    @app.get("/cbcc/dependencies/{dependency_id}")
    def read_dependency(
        dependency_id: str,
        x_agent_id: str | None = Header(default=None),
        x_agent_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        agent = actor(x_agent_id, x_agent_token, "memory.read", "")
        try:
            return get_dependency(service.db, dependency_id, agent_id=agent)
        except FederationError as exc:
            raise _fail(exc) from exc

    @app.post("/cbcc/claims/{claim_id}/evaluate")
    def evaluate(
        claim_id: str,
        body: dict[str, Any] = Body(default_factory=dict),
        x_agent_id: str | None = Header(default=None),
        x_agent_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        home = str(body.get("home_bank_id") or "")
        agent = actor(x_agent_id, x_agent_token, "memory.write", home)
        _ = agent
        try:
            return evaluate_claim(
                service.db,
                claim_id,
                home_bank_id=home,
                reason=str(body.get("evaluation_reason") or ""),
                expected_revision=body.get("expected_revision"),
                idempotency_key=str(body.get("idempotency_key") or ""),
                wait_downstream=False,
            )
        except FederationError as exc:
            raise _fail(exc) from exc

    @app.get("/cbcc/evaluations/{evaluation_id}")
    def read_evaluation(
        evaluation_id: str,
        x_agent_id: str | None = Header(default=None),
        x_agent_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        agent = actor(x_agent_id, x_agent_token, "memory.read", "")
        try:
            return get_evaluation(service.db, evaluation_id, agent_id=agent, admin=False)
        except FederationError as exc:
            raise _fail(exc) from exc

    @app.get("/cbcc/impact/preview")
    def preview(
        source_bank_id: str,
        source_object_ref: str,
        x_agent_id: str | None = Header(default=None),
        x_agent_token: str | None = Header(default=None),
    ) -> dict[str, Any]:
        agent = actor(x_agent_id, x_agent_token, "memory.read", source_bank_id)
        try:
            return impact_preview(
                service.db,
                agent_id=agent,
                source_bank_id=source_bank_id,
                source_object_ref=source_object_ref,
            )
        except FederationError as exc:
            raise _fail(exc) from exc
