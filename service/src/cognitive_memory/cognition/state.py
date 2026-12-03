"""Opt-in CCA-1 state projection. Each measurement has its own source."""
from __future__ import annotations

from datetime import datetime
from math import isfinite
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from cognitive_memory.security.context import SecurityContext


class StateValue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    value: float
    unit: str
    source_ref: str
    model_version: str | None = None

    @field_validator("unit", "source_ref")
    @classmethod
    def require_provenance(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("unit and source are required")
        return value


class AuthorizationScope(BaseModel):
    """Immutable projection of resolved access, never accepted as a grant."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    bank: str
    agent: str
    scope: tuple[str, ...]
    purpose_constraints: tuple[str, ...]

    @classmethod
    def from_resolved(cls, security: SecurityContext) -> AuthorizationScope:
        return cls(bank=security.bank_id, agent=security.agent_id,
                   scope=tuple(security.access_scope),
                   purpose_constraints=tuple(security.purpose_constraints))


class CognitiveState(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    object_ref: str
    evidence_confidence: StateValue | None = None
    precision: StateValue | None = None
    volatility: StateValue | None = None
    accessibility: StateValue | None = None
    salience: StateValue | None = None
    temporal_scope: tuple[datetime | None, datetime | None] | None = None
    plasticity_policy: str | None = None
    expression_policy: str | None = None
    authorization_scope: AuthorizationScope | None = None

    @field_validator("temporal_scope")
    @classmethod
    def valid_time_bounds(cls, bounds):
        if bounds is None:
            return None
        start, end = bounds
        if any(value is not None and value.utcoffset() is None for value in bounds):
            raise ValueError("temporal scope requires timezone-aware boundaries")
        if start is not None and end is not None and start >= end:
            raise ValueError("temporal scope ends before or at its start")
        return bounds

    @field_validator("evidence_confidence")
    @classmethod
    def probability_range(cls, measurement: StateValue | None) -> StateValue | None:
        if measurement is not None and (measurement.unit != "probability" or not 0 <= measurement.value <= 1):
            raise ValueError("evidence confidence requires a probability in [0, 1]")
        return measurement

    @field_validator("precision", "volatility")
    @classmethod
    def nonnegative(cls, measurement: StateValue | None) -> StateValue | None:
        if measurement is not None and measurement.value < 0:
            raise ValueError("measurement must be nonnegative")
        return measurement


def gaussian_precision(
    variance: StateValue | None, *, observation_model: Literal["gaussian"] | None
) -> tuple[StateValue | None, str | None]:
    if observation_model != "gaussian" or variance is None or not variance.model_version:
        return None, "unknown_observation_model"
    if variance.value <= 0:
        return None, "invalid_variance"
    precision = 1.0 / variance.value
    if not isfinite(precision):
        return None, "precision_overflow"
    return StateValue(value=precision, unit=f"1/({variance.unit})",
                      source_ref=variance.source_ref, model_version=variance.model_version), None
