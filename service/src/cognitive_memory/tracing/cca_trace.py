"""Minimal structured CCA trace receipt, never a cognitive observation."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CCATraceReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    request_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    policy_version: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.:-]+$")
    stage: Literal["state", "lineage", "temporal", "governance"]
    outcome: Literal["ok", "unavailable", "budget_exhausted"]
    duration_ms: float | None = Field(default=None, ge=0)
    budget_units: int | None = Field(default=None, ge=0)
    spent_units: int | None = Field(default=None, ge=0)
    successful: int | None = Field(default=None, ge=0)
    evaluated: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_counters(self) -> CCATraceReceipt:
        if self.successful is not None and (self.evaluated is None or self.successful > self.evaluated):
            raise ValueError("success counter requires a valid denominator")
        if (self.spent_units is not None and self.budget_units is not None
                and self.spent_units > self.budget_units):
            raise ValueError("spent units exceed budget")
        return self

    @property
    def success_rate(self) -> float | None:
        if self.successful is None or not self.evaluated:
            return None
        return self.successful / self.evaluated


class RuntimeTraceReceipt(BaseModel):
    """Opaque operation metadata, with no user or provider strings."""
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    request_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    run_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    policy_version: Literal["u3-preview.v1"]
    stage: Literal["request", "tool", "maintenance"]
    duration_ms: float = Field(ge=0)
    evaluated: int = Field(ge=1)
    successful: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_denominator(self):
        if self.successful > self.evaluated:
            raise ValueError("invalid_trace_denominator")
        return self
