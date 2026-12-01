from math import inf, nan

import pytest
from pydantic import ValidationError

from cognitive_memory.cognition.state import AuthorizationScope, CognitiveState, StateValue, gaussian_precision
from cognitive_memory.security.context import SecurityContext


def test_state_axes_have_independent_provenance_and_unknown():
    state = CognitiveState(object_ref="claim-1", salience=StateValue(value=0, unit="score", source_ref="task-1"))
    assert state.evidence_confidence is None and state.salience.value == 0
    assert CognitiveState.model_validate_json(state.model_dump_json()) == state
    with pytest.raises(ValidationError):
        state.salience.value = 1


@pytest.mark.parametrize("value", [inf, nan])
def test_nonfinite_state_rejected(value):
    with pytest.raises(ValidationError):
        StateValue(value=value, unit="score", source_ref="task-1")


def test_precision_requires_versioned_observation_model():
    variance = StateValue(value=4, unit="seconds²", source_ref="calibration", model_version="v1")
    assert gaussian_precision(variance, observation_model=None)[0] is None
    assert gaussian_precision(variance, observation_model="gaussian")[0].value == .25
    zero = StateValue(value=0, unit="seconds²", source_ref="calibration", model_version="v1")
    assert gaussian_precision(zero, observation_model="gaussian") == (None, "invalid_variance")


def test_authorization_projection_freezes_scope_and_score_cannot_be_confidence():
    ctx = SecurityContext(bank_id="shared", access_scope=["project"])
    projected = AuthorizationScope.from_resolved(ctx)
    ctx.access_scope.append("private")
    assert projected.scope == ("project",)
    with pytest.raises(ValidationError):
        CognitiveState(object_ref="claim", evidence_confidence=StateValue(value=.5, unit="score", source_ref="rank"))
