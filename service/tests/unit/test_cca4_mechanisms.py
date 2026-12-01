from dataclasses import replace

import pytest

from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.metacognition.adaptive_control import Option, choose_action
from cognitive_memory.metacognition.calibration import (
    Cohort, LabeledPrediction, beta_base_rate, calibration_metrics, fit_isotonic, fit_temperature,
)
from cognitive_memory.metacognition.diagnostics import Action, Issue, Signals, diagnose
from test_consolidation_round import service

COHORT = Cohort("recall", "v1", "fixture", "retrieval_correctness")
CLEAR = Signals(permitted=True, resources_available=True, evidence_available=True)


@pytest.mark.parametrize("signal,issue", [
    ({"evidence_available": False}, Issue.MISSING),
    ({"opposing_evidence": True}, Issue.CONFLICT),
    ({"ambiguous": True}, Issue.AMBIGUITY),
    ({"entity_mismatch": True}, Issue.ENTITY),
    ({"expired": True}, Issue.TEMPORAL),
    ({"reasoning_error": True}, Issue.REASONING),
    ({"schema_inapplicable": True}, Issue.SCHEMA),
    ({"permitted": None}, Issue.PERMISSION),
    ({"resources_available": False}, Issue.RESOURCE),
    ({"evidence_available": None}, Issue.UNKNOWN),
])
def test_structured_diagnoses(signal, issue):
    assert diagnose(replace(CLEAR, **signal)) == (issue,)


def test_beta_base_rate_requires_independent_comparable_groups():
    rows = [LabeledPrediction("a", 1, True), LabeledPrediction("b", -1, False)]
    args = dict(cohort=COHORT, alpha=2, beta=1, min_groups=2)
    posterior = beta_base_rate(rows, requested=COHORT, **args)
    assert posterior.probability == pytest.approx(.6)
    assert posterior.independent_groups == 2
    assert beta_base_rate(rows, requested=replace(COHORT, algorithm_version="v2"), **args) is None
    assert beta_base_rate(rows[:1], requested=COHORT, **args) is None
    with pytest.raises(ValueError, match="independent"):
        beta_base_rate(rows + [rows[0]], requested=COHORT, **args)


@pytest.mark.parametrize("method", ["temperature", "isotonic"])
def test_calibration_disjoint_and_cohort_scoped(method):
    train = [LabeledPrediction(str(i), p, y) for i,(p,y) in enumerate(
        [(-2,False),(-2,True),(-1,False),(1,True),(2,False),(2,True)])]
    if method == "temperature":
        model = fit_temperature(train, cohort=COHORT,min_groups=4,min_scale=.05,max_scale=2)
        assert .05 <= model.scale <= 2
    else:
        model = fit_isotonic(train, cohort=COHORT,min_groups=4)
        probabilities = [model.predict(i, requested=COHORT) for i in [-3,-2,-1,0,1,2,3]]
        assert probabilities == sorted(probabilities)
    with pytest.raises(ValueError, match="leaked"):
        calibration_metrics(train, cohort=COHORT, bins=5, calibrator=model)
    assert model.predict(2, requested=replace(COHORT, target="claim_truth")) is None
    assert model.predict(float("nan"), requested=COHORT) is None
    test = [LabeledPrediction("x", 1, False), LabeledPrediction("y", 1, True)]
    result = calibration_metrics(test, cohort=COHORT, bins=5, calibrator=model)
    assert result["n"] == 2 and 0 <= result["ece"] <= 1
    assert result["risk_coverage"] == [{"threshold":model.predict(1,requested=COHORT),"coverage":1.0,"risk":.5}]


def choose(signals, options=(), **kwargs):
    args = dict(budget=4,cost_per_unit=.1,estimated_answer_risk=.1,max_answer_risk=.2,
                authorized=lambda _: True,recheck=lambda: True)
    return choose_action(signals, options, **(args | kwargs))


def test_diagnosis_applies_action_allowlist_and_cost_limit():
    options = [Option(Action.RETRIEVE,1,.8), Option(Action.VERIFY,1,.4), Option(Action.RECOMPUTE_TMS,5,1)]
    signals = replace(CLEAR, opposing_evidence=True)
    assert choose(signals,options).action == Action.VERIFY
    assert choose(signals,options,use_diagnosis=False).action == Action.RETRIEVE
    assert choose(signals,options,authorized=lambda _: False).action == Action.PAUSE
    assert choose(signals,[Option(Action.VERIFY,1,.01)]).action == Action.PAUSE


def test_hard_permission_gate_and_unknown_calibration():
    def must_not_read_options():
        raise AssertionError("denied request enumerated actions")
        yield
    assert choose(replace(CLEAR, permitted=False),must_not_read_options()).action == Action.REFUSE
    assert choose(replace(CLEAR, resources_available=False),must_not_read_options()).action == Action.PAUSE
    assert choose(CLEAR,estimated_answer_risk=None).action == Action.PAUSE
    assert choose(CLEAR).action == Action.ANSWER


def test_revoke_on_temporary_bank_while_considering_action(service):
    db = service.db
    register_agent(db,agent_id="cca4-agent")
    token = issue_grant(db,"cca4-agent",permissions=["memory.read"],banks=["personal"])["agent_token"]
    initial = authenticate_agent(db,"cca4-agent",token)
    def fresh():
        try:
            now = authenticate_agent(db,"cca4-agent",token)
        except AgentAccessError:
            return False
        return (now.id,now.revision)==(initial.id,initial.revision)
    def authorize(action):
        revoke_grant(db,"cca4-agent")
        return True
    assert choose(CLEAR,[Option(Action.VERIFY,1,1)],authorized=authorize,recheck=fresh).action == Action.REFUSE
