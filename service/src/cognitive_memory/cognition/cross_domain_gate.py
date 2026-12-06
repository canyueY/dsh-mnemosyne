"""CCP Gate: classify intent without granting permission or performing writes."""
from dataclasses import dataclass
from typing import Callable, Literal

from cognitive_memory.cognition.capability_trajectory import TaskConditions
from cognitive_memory.cognition.domain_router import Domain
from cognitive_memory.cognition.profile_scope import ProfileScope

Operation = Literal["read", "write"]
_READABLE = {"WCD", "PCD", "shared"}
_WRITE_KINDS = {"WCD": {"attempt", "handoff", "expression"},
                "PCD": {"preference", "expression"}}


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    code: str
    audit_ref: str | None = None


def evaluate_gate(*, source: Domain, target: Domain, operation: Operation,
                  kind: str, scope: ProfileScope, authorized: bool,
                  conditions: TaskConditions | None = None, shared_authorized: bool = False,
                  audit_shared_read: Callable[[], str | None] | None = None) -> GateDecision:
    if not authorized:
        return GateDecision(False, "scope_denied")
    if source not in _READABLE or target not in _READABLE:
        return GateDecision(False, "domain_unresolved")
    if operation == "write":
        if source != target:
            code = {("WCD", "PCD"): "work_to_personal_write_blocked",
                    ("PCD", "WCD"): "personal_to_work_write_blocked"}.get(
                        (source, target), "cross_domain_write_blocked")
            return GateDecision(False, code)
        if kind not in _WRITE_KINDS.get(target, set()):
            return GateDecision(False, "write_kind_blocked")
        if kind in {"attempt", "handoff"} and (
            conditions is None or conditions.scope != scope
            or not all(value.strip() for value in (
                conditions.task_family, conditions.strategy, conditions.tool_version,
                conditions.assistance, conditions.evaluation_version,
            ))
        ):
            return GateDecision(False, "task_conditions_required")
        return GateDecision(True, "same_domain_write")
    if source == target and target != "shared":
        return GateDecision(True, "same_domain_read")
    if not shared_authorized:
        return GateDecision(False, "shared_authorization_required")
    receipt = audit_shared_read() if audit_shared_read else None
    if not receipt:
        return GateDecision(False, "shared_read_requires_filtered_receipt")
    return GateDecision(True, "shared_read", receipt)
