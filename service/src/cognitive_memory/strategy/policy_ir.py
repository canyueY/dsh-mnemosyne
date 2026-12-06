"""Closed, versioned data model for WP07 policy artifacts."""
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from cognitive_memory.cognition.profile_scope import ProfileScope

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")]
Bank = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
Kind = Literal["prompt", "skill", "procedure", "tool_contract", "hook",
               "decision", "reminder", "reframe"]
Host = Literal["dsh", "desktop"]


class Closed(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Effect(Closed):
    effect_id: Identifier
    operation: Identifier
    bank_id: Bank
    domain: Literal["WCD", "PCD", "shared", "global"]
    target_id: Identifier
    due_at: AwareDatetime | None = None
    expires_at: AwareDatetime | None = None


class PolicyStep(Closed):
    step_id: Identifier
    needs: tuple[Identifier, ...] = Field(default=(), max_length=16)
    conditions: tuple[Identifier, ...] = Field(default=(), max_length=16)
    action: Effect | None = None


class PolicyIR(Closed):
    schema_version: Literal["policy-ir.v1"] = "policy-ir.v1"
    policy_id: Identifier
    policy_version: Identifier
    host: Host
    kind: Kind
    subject: Identifier
    bank_id: Bank
    task_id: Identifier
    scene: Identifier
    domain: Literal["WCD", "PCD", "shared", "global"]
    goal: Identifier
    success_criteria: tuple[Identifier, ...] = Field(min_length=1, max_length=16)
    hard_constraints: tuple[Identifier, ...] = Field(default=(), max_length=16)
    valid_until: AwareDatetime
    # Review text is inert in both host envelopes. It is never a tool argument.
    review_text: Annotated[str, StringConstraints(max_length=4000)] | None = None
    steps: tuple[PolicyStep, ...] = Field(default=(), max_length=16)
    effect_manifest: tuple[Effect, ...] = Field(default=(), max_length=8)

    def scope(self):
        return ProfileScope(self.subject, self.bank_id, (
            ("domain", self.domain), ("scene", self.scene), ("task_id", self.task_id),
        ))


class ArtifactBody(Closed):
    host_format: Literal["dsh.policy-review.v1", "desktop.policy-review.v1"]
    ir: PolicyIR
    step_order: tuple[Identifier, ...]
    effect_manifest: tuple[Effect, ...]


class PolicyArtifact(Closed):
    body: ArtifactBody
    sha256: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
