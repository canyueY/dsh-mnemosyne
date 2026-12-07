"""Classify read-only scheduling signals without granting execution authority."""
from dataclasses import dataclass
from typing import Literal

from cognitive_memory.cognition.domain_router import Domain

ReviewState = Literal["clear", "NeedsReview", "unknown"]
# Fast is limited to rendering a known, inert procedure preview. New operations
# need an explicit risk classification before they can use this route.
FAST_OPERATION = "procedure.preview"
FAMILIAR_AT = 0.80


@dataclass(frozen=True)
class Checkpoint:
    code: str
    required: bool = True
    confirmed: bool = False


@dataclass(frozen=True)
class RoutingAdvice:
    route: Literal["Fast", "Slow"]
    system: Literal["A", "B"]
    evidence_path: Literal["static_procedure", "MCRE/ECR"]
    salient_checkpoints: tuple[Checkpoint, ...]


def route_system(*, domain: Domain, cross_domain: bool, operation: str,
                 risk: Literal["low", "high", "unknown"], familiarity: float,
                 review: ReviewState, procedure_available: bool, habitual_review: bool) -> RoutingAdvice:
    guarded = {
        "confirm_risk_and_permit": operation != FAST_OPERATION or risk != "low",
        "resolve_review": review != "clear",
        "verify_domain_and_scope": cross_domain or domain not in {"WCD", "PCD"},
        "validate_task_familiarity": not FAMILIAR_AT <= familiarity <= 1,
        "verify_static_procedure": not procedure_available,
        "confirm_habit_sensitive_step": habitual_review,
    }
    checkpoints = tuple(Checkpoint(code) for code, required in guarded.items() if required)
    if checkpoints:
        return RoutingAdvice("Slow", "B", "MCRE/ECR", (Checkpoint("close_evidence"), *checkpoints))
    return RoutingAdvice("Fast", "A", "static_procedure", ())
