# -*- coding: utf-8 -*-
"""Governed execution for background cognition. A dispatcher is not an administrator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from cognitive_memory.cbcc_federation import FederationError, process_bank
from cognitive_memory.identity.grants import audit, get_active_grant
from cognitive_memory.storage.ids import new_id


class ExecutionError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _expires(seconds: int = 300) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class ExecutionContext:
    principal_id: str
    principal_type: str
    execution_id: str
    execution_type: str
    home_bank_id: str
    allowed_banks: tuple[str, ...]
    grant_revision: int
    authorization_scope: str
    task_id: str
    correlation_id: str
    issued_at: str
    expires_at: str

    def allows(self, bank: str) -> bool:
        return bank in self.allowed_banks


def issue_service_context(
    db: Any,
    *,
    principal_id: str,
    home_bank_id: str,
    write_banks: list[str],
    read_banks: list[str] | None = None,
    scope: str = "cbcc.consumer.evaluate",
    correlation_id: str = "",
) -> ExecutionContext:
    """Bind a service principal to an explicit write scope. Node admin is refused."""
    if principal_id == "node:admin" or principal_id.startswith("node:"):
        raise ExecutionError("dispatcher_not_admin")
    if principal_id.startswith("user:"):
        raise ExecutionError("principal_type_rejected")
    banks = tuple(dict.fromkeys([*write_banks, *(read_banks or [])]))
    if home_bank_id not in write_banks:
        raise ExecutionError("home_bank_not_writable")
    grant = get_active_grant(db, principal_id)
    if grant is None:
        raise ExecutionError("no_grant")
    if any(bank not in set(grant.banks) for bank in banks):
        raise ExecutionError("bank_outside_grant")
    if "memory.write" not in set(grant.permissions):
        raise ExecutionError("permission_denied")
    conn = db.connect()
    row = conn.execute(
        "SELECT metadata_json FROM identity_principals WHERE id=?",
        (principal_id,),
    ).fetchone()
    meta = json.loads(row["metadata_json"] or "{}") if row else {}
    if str(meta.get("principal_type") or "") != "service":
        raise ExecutionError("service_principal_required")
    return ExecutionContext(
        principal_id=principal_id,
        principal_type="service",
        execution_id=new_id("exec"),
        execution_type="cbcc.consumer.evaluate",
        home_bank_id=home_bank_id,
        allowed_banks=tuple(write_banks),
        grant_revision=int(grant.revision),
        authorization_scope=scope,
        task_id=new_id("task"),
        correlation_id=correlation_id,
        issued_at=_now(),
        expires_at=_expires(),
    )


def block_principal_jobs(db: Any, principal_id: str) -> int:
    now = _now()
    with db.transaction() as conn:
        cur = conn.execute(
            """
            UPDATE execution_job
            SET status='BLOCKED', result_json=?
            WHERE principal_id=? AND status IN ('QUEUED', 'RUNNING')
            """,
            (json.dumps({"code": "grant_revision_mismatch"}), principal_id),
        )
        return int(cur.rowcount or 0)


def run_governed_once(
    db: Any,
    context: ExecutionContext,
    *,
    consumer_bank_id: str,
    source_bank_id: str = "",
    trigger_event_id: str | None = None,
    budget_leaves: int = 64,
) -> dict[str, Any]:
    """Run one consumer bank. The context's bank list cannot be widened by arguments."""
    path = str(getattr(db, "path", "") or "").lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise ExecutionError("production_forbidden")
    if context.principal_type != "service":
        raise ExecutionError("service_principal_required")
    if context.expires_at < _now():
        raise ExecutionError("execution_expired")
    if consumer_bank_id not in context.allowed_banks or consumer_bank_id != context.home_bank_id:
        raise ExecutionError("bank_outside_context")
    if source_bank_id and source_bank_id == consumer_bank_id:
        pass
    grant = get_active_grant(db, context.principal_id)
    if grant is None or int(grant.revision) != int(context.grant_revision):
        block_principal_jobs(db, context.principal_id)
        raise ExecutionError("grant_revision_mismatch")
    if consumer_bank_id not in set(grant.banks):
        raise ExecutionError("bank_outside_grant")
    now = _now()
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO execution_job(
              execution_id, principal_id, principal_type, execution_type, home_bank_id,
              allowed_banks_json, grant_revision, authorization_scope, task_id, correlation_id,
              trigger_event_id, source_bank_id, consumer_bank_id, dependency_revision,
              budget_leaves, status, issued_at, expires_at, result_json
            ) VALUES (?, ?, 'service', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 'RUNNING', ?, ?, '{}')
            """,
            (
                context.execution_id, context.principal_id, context.execution_type, context.home_bank_id,
                json.dumps(list(context.allowed_banks)), context.grant_revision, context.authorization_scope,
                context.task_id, context.correlation_id, trigger_event_id, source_bank_id or None,
                consumer_bank_id, int(budget_leaves), context.issued_at, context.expires_at,
            ),
        )
    try:
        result = process_bank(
            db,
            consumer_bank_id,
            budget_leaves=budget_leaves,
            execution_id=context.execution_id,
            execution_agent_id=context.principal_id,
            execution_grant_revision=context.grant_revision,
        )
    except FederationError as exc:
        _finish_job(db, context, "BLOCKED" if exc.code == "grant_revision_mismatch" else "FAILED", exc.code)
        raise ExecutionError(exc.code) from exc
    _finish_job(db, context, "COMPLETED", "")
    audit(
        db,
        agent_id=context.principal_id,
        action="execute",
        decision="allow",
        resource="cbcc.worker",
        detail={
            "execution_id": context.execution_id,
            "consumer_bank_id": consumer_bank_id,
            "trigger_event_id": trigger_event_id or "",
            "correlation_id": context.correlation_id,
        },
    )
    chain = _chain(db, context.execution_id)
    return {"execution_id": context.execution_id, "result": result, "chain": chain, "finished_at": now}


def _finish_job(db: Any, context: ExecutionContext, status: str, code: str) -> None:
    with db.transaction() as conn:
        conn.execute(
            "UPDATE execution_job SET status=?, result_json=? WHERE execution_id=?",
            (status, json.dumps({"code": code}), context.execution_id),
        )


def _chain(db: Any, execution_id: str) -> list[dict[str, Any]]:
    conn = db.connect()
    rows = conn.execute(
        """
        SELECT evaluation_id, trigger_event_id, belief_revision, dependency_snapshot
        FROM claim_evaluation_record WHERE execution_id=?
        """,
        (execution_id,),
    ).fetchall()
    out = []
    for row in rows:
        deps = json.loads(row["dependency_snapshot"] or "[]")
        dep_id = deps[0]["dependency_id"] if deps else ""
        out.append({
            "execution_id": execution_id,
            "event_id": row["trigger_event_id"],
            "dependency_id": dep_id,
            "evaluation_id": row["evaluation_id"],
            "belief_revision": row["belief_revision"],
        })
    return out
