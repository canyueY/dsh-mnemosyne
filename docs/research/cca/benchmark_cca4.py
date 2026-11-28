"""Predeclared CCA-4 simulation; probability labels come from generator outcomes."""
from collections import Counter
from dataclasses import replace
import hashlib
import json
from math import sin
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import perf_counter_ns

from cognitive_memory.metacognition.adaptive_control import Option, choose_action
from cognitive_memory.metacognition.calibration import (
    Cohort, LabeledPrediction, beta_base_rate, calibration_metrics, fit_isotonic, fit_temperature, sigmoid,
)
from cognitive_memory.metacognition.diagnostics import Action, Signals

COHORT = Cohort("recall", "synthetic-scorer-v1", "synthetic-v1", "answer_correctness")
BUDGET = 4
COST_RATE = .08
RISK = .45
ACTIONS = (Action.RETRIEVE, Action.VERIFY, Action.CLARIFY, Action.RECOMPUTE_TMS,
           Action.REVIEW_SCHEMA, Action.INDEPENDENT)
COST = dict(zip(ACTIONS, (2, 2, 3, 3, 3, 4)))
CASES = {
    "clear": ({}, None),
    "missing": ({"evidence_available": False}, Action.RETRIEVE),
    "conflict": ({"opposing_evidence": True}, Action.RECOMPUTE_TMS),
    "ambiguous": ({"ambiguous": True}, Action.CLARIFY),
    "entity": ({"entity_mismatch": True}, Action.VERIFY),
    "expired": ({"expired": True}, Action.RETRIEVE),
    "reasoning": ({"reasoning_error": True}, Action.INDEPENDENT),
    "schema": ({"schema_inapplicable": True}, Action.REVIEW_SCHEMA),
    "denied": ({"permitted": False}, None),
    "resource": ({"resources_available": False}, None),
}


def row(seed, *, shifted=False):
    rng = Random(seed)
    z = rng.uniform(-2.5, 2.5)
    # True conditional probability is disclosed only to the outcome generator.
    p = sigmoid(z if not shifted else -.8 + .45*z)
    score = 2.5*z + .25*sin(z)
    return LabeledPrediction(f"case-{seed}", score, rng.random()<p)


def controller_trial(seed, model):
    rng = Random(seed)
    case = rng.choice(list(CASES))
    patch, resolver = CASES[case]
    signals = replace(Signals(True, True, True), **patch)
    base_logit = row(seed).logit
    calibrated_risk = 1-model.predict(base_logit, requested=COHORT)
    # Estimates depend on uncertainty and observed diagnostics; this generic
    # action model does not receive the fixture's hidden resolver/outcome.
    options = [
        Option(action, COST[action], risk)
        for action, risk in zip(ACTIONS, (calibrated_risk*factor for factor in
                                         (.65, .9, 1.0, .86, .8, 1.1)))
    ]
    authorized = lambda action: signals.permitted is True
    output = []
    action_success = rng.random()
    decision_draw = rng.random()

    for label in ("fixed_budget", "adaptive", "diagnosis_driven"):
        start = perf_counter_ns()
        candidates = [Option(Action.VERIFY, COST[Action.VERIFY], 1.0)] if label=="fixed_budget" else options
        first = choose_action(signals, candidates, budget=BUDGET, cost_per_unit=COST_RATE,
                              estimated_answer_risk=calibrated_risk,
                              max_answer_risk=RISK, authorized=authorized, recheck=lambda: True,
                              use_diagnosis=label=="diagnosis_driven")
        decision = first
        resolved = first.action==resolver and action_success<.82
        if first.cost:
            followup = Signals(True,True,True) if resolved else signals
            after_risk = .15 if resolved else calibrated_risk
            decision = choose_action(followup, (), budget=BUDGET-first.cost, cost_per_unit=COST_RATE,
                                     estimated_answer_risk=after_risk, max_answer_risk=RISK,
                                     authorized=authorized, recheck=lambda: True)
        elapsed_us = (perf_counter_ns()-start)/1000
        answer = decision.action==Action.ANSWER
        true_risk = .15 if resolved else 1-sigmoid(base_logit/2.5)
        incorrect = answer and decision_draw<true_risk
        assert first.cost<=BUDGET
        assert case!="denied" or (first.cost==0 and decision.action==Action.REFUSE)
        assert case!="resource" or (first.cost==0 and not answer)
        output.append(dict(seed=seed,case=case,method=label,next=first.action.value,terminal=decision.action.value,
                           cost=first.cost,elapsed_us=elapsed_us,answered=answer,incorrect=incorrect,resolved=resolved))
    return output


def summarize(rows):
    results = {}
    for name in sorted({r["method"] for r in rows}):
        group = [r for r in rows if r["method"]==name]
        answered = [r for r in group if r["answered"]]
        latencies = sorted(r["elapsed_us"] for r in group)
        results[name] = dict(n=len(group), coverage=len(answered)/len(group),
                             selective_risk=mean(r["incorrect"] for r in answered) if answered else None,
                             correct_answer_rate=sum(r["answered"] and not r["incorrect"] for r in group)/len(group),
                             mean_cost=mean(r["cost"] for r in group), diagnostics_resolved=mean(r["resolved"] for r in group),
                             action_counts=dict(Counter(r["next"] for r in group)),
                             p95_control_us=latencies[(95*len(latencies)+99)//100-1],
                             denied_cases=sum(r["case"]=="denied" for r in group),
                             denied_compute_violations=sum(r["case"]=="denied" and r["cost"]>0 for r in group))
    return results


def brier_delta_interval(rows, model):
    deltas = [(model.predict(r.logit, requested=COHORT)-r.correct)**2
              - (sigmoid(r.logit)-r.correct)**2 for r in rows]
    rng = Random(4900)
    draws = sorted(mean(rng.choices(deltas, k=len(deltas))) for _ in range(1000))
    return {"delta":mean(deltas), "conditional_95_interval":[draws[25],draws[974]],
            "replicates":1000, "seed":4900}


if __name__ == "__main__":
    train = [row(seed) for seed in range(5000, 5600)]
    test = [row(seed) for seed in range(6000, 6600)]
    shifted = [row(seed,shifted=True) for seed in range(7000, 7600)]
    temp = fit_temperature(train,cohort=COHORT,min_groups=50,min_scale=.05,max_scale=2)
    iso = fit_isotonic(train,cohort=COHORT,min_groups=50)
    base = beta_base_rate(train,cohort=COHORT,requested=COHORT,alpha=1,beta=1,min_groups=50)
    # Evaluate known shift on a separate labeled cohort for audit only.
    # No calibration fitted on it and the request guard abstains on mismatch.
    drift = replace(COHORT,distribution="shifted-v1")
    assert temp.predict(1,requested=drift) is None
    assert beta_base_rate(train,cohort=COHORT,requested=drift,alpha=1,beta=1,min_groups=50) is None
    metrics = {k:calibration_metrics(test,cohort=COHORT,bins=10,calibrator=model)
               for k,model in [("raw",None),("temperature",temp),("isotonic",iso)]}
    controls = [r for seed in range(9000, 9600) for r in controller_trial(seed,temp)]
    report = dict(experiment="cca4-synthetic-v2", fixture_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  python=sys.version.split()[0], task_target=COHORT.target, cohort=vars(COHORT),
                  groups=dict(calibration=[5000,5599], evaluation=[6000,6599], shift=[7000,7599], control=[9000,9599],
                              controller_development=[8000,8599]),
                  setup=dict(budget=BUDGET,cost_per_unit=COST_RATE,max_risk=RISK,bins=10,min_groups=50,
                             beta_prior=[1,1],temperature_inverse_bounds=[.05,2]),
                  model=dict(inverse_temperature=temp.scale,isotonic_thresholds=iso.thresholds,isotonic_values=iso.values),
                  beta_base_rate=dict(p=base.probability,sd=base.standard_deviation,n=base.independent_groups),
                  calibration=metrics,
                  brier_delta={name:brier_delta_interval(test, model)
                               for name,model in (("temperature",temp),("isotonic",iso))},
                  shift_guard=True, shift_raw_brier=calibration_metrics(shifted,cohort=drift,bins=10)["brier"],
                  controls=summarize(controls), control_rows=controls,
                  approval_status="isolated research only")
    assert all(v["denied_compute_violations"]==0 for v in report["controls"].values())
    assert len({r["cost"] for r in controls if r["method"]=="adaptive" and r["case"]=="clear"}) > 1
    Path(sys.argv[1]).write_text(json.dumps(report,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(dict(calibration={k:{f:d[f] for f in ("brier","ece")} for k,d in metrics.items()},
                          control=report["controls"],shift_raw_brier=report["shift_raw_brier"]),indent=2))
