"""Separate user, runtime, persona, and inferred state. None of these writes a fact."""

from cognitive_memory.state.profile import (
    apply_bias,
    exposure,
    profile_hypothesis,
    record_state,
    revise_self_model,
)

__all__ = [
    "apply_bias",
    "exposure",
    "profile_hypothesis",
    "record_state",
    "revise_self_model",
]
