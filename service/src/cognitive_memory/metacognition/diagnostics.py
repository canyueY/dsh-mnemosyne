"""Structured diagnoses for isolated CCA-4. Inputs must be observed signals."""
from dataclasses import dataclass
from enum import Enum


class Issue(str, Enum):
    PERMISSION = "permission"
    RESOURCE = "resource"
    ENTITY = "entity"
    TEMPORAL = "temporal"
    AMBIGUITY = "ambiguity"
    CONFLICT = "evidence_conflict"
    SCHEMA = "schema_inapplicable"
    REASONING = "reasoning_error"
    MISSING = "missing_knowledge"
    UNKNOWN = "unknown"


class Action(str, Enum):
    ANSWER = "answer"
    RETRIEVE = "retrieve"
    VERIFY = "verify"
    INDEPENDENT = "independent_reasoning"
    CLARIFY = "clarify"
    RECOMPUTE_TMS = "recompute_tms"
    REVIEW_SCHEMA = "review_schema"
    PAUSE = "pause"
    REFUSE = "refuse"


@dataclass(frozen=True)
class Signals:
    permitted: bool | None
    resources_available: bool | None = None
    evidence_available: bool | None = None
    opposing_evidence: bool = False
    ambiguous: bool = False
    entity_mismatch: bool = False
    expired: bool = False
    reasoning_error: bool = False
    schema_inapplicable: bool = False


ROUTES = {
    Issue.ENTITY: frozenset({Action.CLARIFY, Action.VERIFY}),
    Issue.TEMPORAL: frozenset({Action.RETRIEVE, Action.VERIFY}),
    Issue.AMBIGUITY: frozenset({Action.CLARIFY}),
    Issue.CONFLICT: frozenset({Action.RECOMPUTE_TMS, Action.VERIFY}),
    Issue.SCHEMA: frozenset({Action.REVIEW_SCHEMA}),
    Issue.REASONING: frozenset({Action.INDEPENDENT, Action.VERIFY}),
    Issue.MISSING: frozenset({Action.RETRIEVE, Action.CLARIFY}),
    Issue.UNKNOWN: frozenset({Action.CLARIFY, Action.VERIFY}),
}


def diagnose(signals: Signals) -> tuple[Issue, ...]:
    issues = []
    for present, issue in (
        (signals.permitted is not True, Issue.PERMISSION),
        (signals.resources_available is False, Issue.RESOURCE),
        (signals.entity_mismatch, Issue.ENTITY),
        (signals.expired, Issue.TEMPORAL),
        (signals.ambiguous, Issue.AMBIGUITY),
        (signals.opposing_evidence, Issue.CONFLICT),
        (signals.schema_inapplicable, Issue.SCHEMA),
        (signals.reasoning_error, Issue.REASONING),
        (signals.evidence_available is False, Issue.MISSING),
        (signals.evidence_available is None, Issue.UNKNOWN),
    ):
        if present:
            issues.append(issue)
    return tuple(issues)
