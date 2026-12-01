"""Isolated prediction-error diagnostics and non-mutating schema routes."""
from dataclasses import dataclass
from math import isfinite, log, pi
from typing import Literal

from cognitive_memory.cognition.schema_evolution import classify_evolution


@dataclass(frozen=True)
class Review:
    reason: str
    residual: float | None = None
    surprise: float | None = None
    kind: str = "hypothesis"


def prediction_review(*, correction: bool = False, observation: float | None = None,
                      prediction: float | None = None, variance: float | None = None,
                      calibrated_model: str | None = None, max_nll: float | None = None) -> Review | None:
    if correction:
        return Review("explicit_correction")
    if not calibrated_model or any(x is None or not isfinite(x) for x in (observation, prediction, variance, max_nll)):
        return None
    if variance <= 0:
        raise ValueError("variance must be positive")
    residual = observation - prediction
    scaled = residual / variance ** .5
    surprise = .5 * (log(2 * pi) + log(variance) + scaled * scaled)
    if not isfinite(surprise):
        raise ValueError("prediction outside numerical range")
    return Review("prediction_error", residual, surprise) if surprise > max_nll else None


@dataclass(frozen=True)
class ClaimShape:
    entity: str | None
    predicate: str | None
    scope: str | None
    polarity: bool | None
    value: str | None
    time_key: str | None


def structured_review(previous: ClaimShape, current: ClaimShape, *, correction: bool = False) -> Review | None:
    if correction:
        return Review("explicit_correction")
    if not all((previous.entity, previous.predicate, previous.scope, previous.time_key)):
        return None
    if (previous.entity, previous.predicate, previous.scope, previous.time_key) != (
        current.entity, current.predicate, current.scope, current.time_key
    ):
        return None
    known_difference = (
        previous.polarity is not None and current.polarity is not None and previous.polarity != current.polarity
        or previous.value is not None and current.value is not None and previous.value != current.value
    )
    return Review("structured_difference") if known_difference else None


@dataclass(frozen=True)
class SchemaProposal:
    route: Literal["MERGE", "UPDATE", "CREATE", "DEFER"]
    semantic: str | None
    target: str | None
    source_refs: tuple[str, ...]
    reason: str
    loss_notes: tuple[str, ...] = ()
    kind: str = "hypothesis"


def schema_route(*, target: str | None, entity_compatible: bool | None, time_compatible: bool | None,
                 novel: bool | None, applicability_changed: bool, support: frozenset[str],
                 counter: frozenset[str], refs: tuple[str, ...], min_support: int,
                 loss_notes: tuple[str, ...] = ()) -> SchemaProposal:
    if min_support < 1:
        raise ValueError("positive support threshold required for isolated experiment")
    sources = tuple(dict.fromkeys(ref for ref in refs if ref))
    semantic = classify_evolution(supporting_count=len(support-counter), counter_count=len(counter),
                                 applicability_changed=applicability_changed) if support or counter else None
    if len(support-counter) < min_support or not sources or novel is None:
        return SchemaProposal("DEFER", semantic, target, sources, "insufficient_evidence")
    if counter:
        return SchemaProposal("DEFER", semantic, target, sources, "retained_counterevidence")
    if not target and novel:
        return SchemaProposal("CREATE", semantic, None, sources, "supported_novelty")
    if not target or entity_compatible is not True or time_compatible is not True or novel:
        return SchemaProposal("DEFER", semantic, target, sources, "unresolved_compatibility")
    if applicability_changed:
        return SchemaProposal("UPDATE", semantic, target, sources, "scope_changed")
    if not loss_notes:
        return SchemaProposal("DEFER", semantic, target, sources, "loss_statement_required")
    return SchemaProposal("MERGE", semantic, target, sources, "compatible", loss_notes)
