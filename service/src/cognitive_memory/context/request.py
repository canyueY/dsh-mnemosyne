# -*- coding: utf-8 -*-
"""Request identity that callers cannot widen."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from cognitive_memory.governance.access import AccessContext


@dataclass(frozen=True)
class RequestContext:
    actor_id: str
    kind: str
    banks: tuple[str, ...]
    permission: str
    request_id: str
    task_context_id: str
    run_id: str
    token_budget: int | None
    experience_refs: tuple[str, ...] = ()
    strategy_refs: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "actor_id": self.actor_id,
            "kind": self.kind,
            "banks": list(self.banks),
            "permission": self.permission,
            "request_id": self.request_id,
            "task_context_id": self.task_context_id,
            "run_id": self.run_id,
            "token_budget": self.token_budget,
            "experience_refs": list(self.experience_refs),
            "strategy_refs": list(self.strategy_refs),
            "client_permissions_ignored": True,
        }


def redact_log_text(text: str) -> str:
    """Correlation text may be logged. Bearer material may not."""
    import re

    return re.sub(r"(?i)(bearer\s+)\S+", r"\1[redacted]", str(text or ""))


def request_context(
    access: AccessContext,
    *,
    request_id: str = "",
    task_context_id: str = "",
    token_budget: int | None = None,
    experience_refs: list[str] | None = None,
    strategy_refs: list[str] | None = None,
) -> RequestContext:
    """Copy only the already-resolved access. Extra client role claims are not accepted."""
    banks = tuple(str(b) for b in (access.banks or []))
    permission = "memory.read"
    if access.permissions and permission not in access.permissions and not access.is_node_admin:
        permission = "none"
    return RequestContext(
        actor_id=str(access.actor_id or ""),
        kind=str(access.kind or ""),
        banks=banks,
        permission=permission,
        request_id=(request_id or uuid.uuid4().hex)[:128],
        task_context_id=str(task_context_id or "")[:128],
        run_id=uuid.uuid4().hex,
        token_budget=token_budget,
        experience_refs=tuple(str(x) for x in (experience_refs or []) if str(x).strip())[:8],
        strategy_refs=tuple(str(x) for x in (strategy_refs or []) if str(x).strip())[:8],
    )
