"""Independent CCA-4 comparisons with paired cases, exact cost and coverage."""
from collections import Counter
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys

from benchmark_cca4 import ACTIONS, CASES, COHORT, row
from cognitive_memory.metacognition.adaptive_control import Option, choose_action
from cognitive_memory.metacognition.calibration import calibration_metrics, fit_temperature, sigmoid
from cognitive_memory.metacognition.diagnostics import Action, Signals

MODES = ("clean", "misdiagnosed", "missed", "multiple", "unmarked_shift")
ARMS = ("fixed", "adaptive", "diagnosis")
# Controlled experiment: one equal-unit diagnostic probe on eligible cases.
# Every arm receives the same actual spend, not merely the same spend cap.
UNIT = 2
TARGET_COVERAGE = .08
STRENGTH = (.65, .9, 1.0, .86, .8, 1.1)
CLEAR = Signals(True, True, True)
ACTIVE = [name for name in CASES if name not in ("clear", "denied", "resource")]


def trial(seed, mode, model):
    rng = Random(seed)
    case = rng.choice(ACTIVE + ["clear", "denied", "resource"])
    base, resolver = CASES[case]
    hidden = [(dict(base), resolver)] if resolver is not None else []
    observed = dict(base)
    second = rng.choice([item for item in ACTIVE if item != case])
    if resolver is not None:
        alternate, second_resolver = CASES[second]
        if mode == "misdiagnosed":
            observed = dict(alternate)
        elif mode == "missed":
            observed = {}
        elif mode == "multiple":
            observed.update(alternate)
            hidden.append((dict(alternate), second_resolver))
    signals = replace(CLEAR, **observed)
    logit = row(seed).logit
    risk = 1-model.predict(logit,requested=COHORT)
    draw = rng.random()
    probe_draw = rng.random()
    results = []
    for arm in ARMS:
        # Every eligible case uses one probe of equal synthetic cost. Benefit
        # coefficients are fixed, with no access to the hidden resolver.
        options = [Option(Action.VERIFY, UNIT, .5)] if arm=="fixed" else [
            Option(action, UNIT, (.1+risk)*factor) for action,factor in zip(ACTIONS,STRENGTH)]
        result = choose_action(signals,options,budget=UNIT,cost_per_unit=0,estimated_answer_risk=risk,
                               max_answer_risk=1,authorized=lambda _: signals.permitted is True,
                               recheck=lambda: True,use_diagnosis=arm=="diagnosis")
        repaired = next((i for i, (_, remedy) in enumerate(hidden) if result.action==remedy), None)
        resolved = repaired is not None and probe_draw<.82
        # Only the probe-specific remedy is removed. Other known problems stay.
        after = dict(observed)
        if resolved:
            after = {k:v for k,v in after.items() if k not in hidden[repaired][0] or
                     any(i != repaired and k in issue for i,(issue,_) in enumerate(hidden))}
        unresolved = len(hidden)-int(resolved)
        true_risk = min(.95, (.15 if resolved else 1-sigmoid(logit/2.5))+.19*unresolved)
        if mode=="unmarked_shift":
            true_risk = min(.95, true_risk+.25)
        followup = replace(CLEAR, **after)
        after_risk = .15 if resolved else risk
        terminal = choose_action(followup,(),budget=0,cost_per_unit=0,
                                 estimated_answer_risk=after_risk,max_answer_risk=1,
                                 authorized=lambda _: signals.permitted is True,recheck=lambda: True)
        assert result.cost == (0 if case in {"denied","resource"} else UNIT)
        assert case!="denied" or terminal.action==Action.REFUSE
        results.append(dict(seed=seed,mode=mode,arm=arm,case=case,spend=result.cost,
                            proposal=result.action.value,eligible=terminal.action==Action.ANSWER,
                            risk=after_risk,incorrect=(draw < true_risk),unresolved=unresolved))
    return results


def split(seeds, model):
    return [r for seed in seeds for mode in MODES for r in trial(seed, mode, model)]


def eligible(rows):
    return sorted((r for r in rows if r["eligible"]),key=lambda r:(r["risk"],r["seed"]))


if __name__=="__main__":
    fit = [row(i) for i in range(5000,5600)]
    model = fit_temperature(fit,cohort=COHORT,min_groups=50,min_scale=.05,max_scale=2)
    development = split(range(10000,10600),model)
    frozen = split(range(11000,11600),model)
    quota = int(600*TARGET_COVERAGE)
    summary = {}
    for mode in MODES:
        summary[mode] = {}
        for arm in ARMS:
            select = lambda rows: [r for r in rows if r["mode"]==mode and r["arm"]==arm]
            dev = eligible(select(development))
            group = select(frozen)
            candidates = eligible(group)
            assert min(len(candidates),len(dev)) >= quota, (mode,arm,len(candidates),len(dev))
            threshold = dev[quota-1]["risk"]
            chosen = candidates[:quota]  # rank-only quota, never uses frozen outcomes
            summary[mode][arm] = dict(cost=sum(r["spend"] for r in group),n=len(group),
                                     matched_n=len(chosen),matched_coverage=len(chosen)/len(group),
                                     matched_error=mean(r["incorrect"] for r in chosen),
                                     unresolved_answers=sum(r["unresolved"]>0 for r in chosen),
                                     frozen_threshold=threshold,
                                     threshold_coverage=sum(r["risk"]<=threshold for r in candidates)/len(group),
                                     options=dict(Counter(r["proposal"] for r in group)))
        assert len({r["cost"] for r in summary[mode].values()})==1
        assert len({r["matched_n"] for r in summary[mode].values()})==1
    # Same logits in paired samples, but labels change. An unlabeled score
    # monitor alone cannot identify this conditional distribution shift.
    normal = [row(i) for i in range(12000,12600)]
    shifted = [row(i,shifted=True) for i in range(12000,12600)]
    assert [r.logit for r in normal]==[r.logit for r in shifted]
    shift = {name:{k:m[k] for k in ("brier","ece")} for name,rows in (("normal",normal),("unmarked_shift",shifted))
             for m in [calibration_metrics(rows,cohort=COHORT,bins=10,calibrator=model)]}
    out = dict(experiment="cca4-independent-v1", digest=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               development=[10000,10599], frozen=[11000,11599], shift_groups=[12000,12599],
               unit=UNIT, target_coverage=TARGET_COVERAGE, summary=summary, shift_calibration=shift)
    Path(sys.argv[1]).write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({m:{a:(r["cost"],r["matched_error"],r["threshold_coverage"],r["unresolved_answers"])
                         for a,r in rr.items()} for m,rr in summary.items()},indent=2))
    print(shift)
