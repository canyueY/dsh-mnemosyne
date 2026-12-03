"""CCA-5 synthetic conditional preference and task outcome controls."""
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys

from cognitive_memory.cognition.capability_trajectory import Attempt, TaskConditions, conditional_trajectory
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord, project_preference
from cognitive_memory.cognition.profile_scope import ProfileScope

AT = datetime(2026,11,28,tzinfo=timezone.utc)
EARLIER = AT-timedelta(days=1)
SEEDS = range(13000,13064)
HELD_OUT = range(14000,14064)


def preference_fixture(seed):
    rng = Random(seed)
    scopes = [ProfileScope(f"synthetic-{seed}", "personal", (("task",x),)) for x in ("coding","meeting","writing")]
    options = ["brief","elaborate"]
    rng.shuffle(options)
    evidence = []
    for j,scope in enumerate(scopes[:2]):
        # Condition-specific independent behavior, one copied item, and two
        # explicitly declared choices. The other context is unobserved.
        for i in range(3):
            ref = f"{j}-{i}"
            evidence.append(PreferenceRecord(ref,ref,scope,"detail",options[j],
                                             "observed_behavior",True,EARLIER))
        evidence.append(replace(evidence[-1],ref=f"copy-{j}"))
        evidence.append(PreferenceRecord(f"statement-{j}",f"statement-{j}",scope,"detail",options[j],
                                         "user_statement",True,EARLIER))
    return scopes, options, evidence


def project(rows, scope, *, time=AT):
    return project_preference(rows,scope=scope,topic="detail",as_of=time,enabled=True,min_roots=2,
                              scan_limit=64,visible=lambda _:True,recheck=lambda:True)


def preference_trials():
    output = []
    for seed in SEEDS:
        scopes, values, rows = preference_fixture(seed)
        for i,scope in enumerate(scopes):
            expected = values[i] if i<2 else None
            view = project(rows,scope)
            # Baseline collapses declarations across context and uses a stable
            # lexical tiebreak, exposing both wrong transfers and overcoverage.
            votes = Counter(r.value for r in rows if r.source=="user_statement")
            pooled = min(votes,key=lambda value:(-votes[value],value))
            output.append(dict(seed=seed,context=scope.context[0][1],expected=expected,
                               scoped=view.value,pooled=pooled))
        replacement = PreferenceRecord("correction","correction",scopes[0],"detail",values[1],
                                       "user_statement",True,AT,replaces="statement-0")
        counter = PreferenceRecord("counter","counter",scopes[0],"detail",values[1],
                                   "observed_behavior",False,AT)
        data = rows+[replacement,counter]
        assert project(data,scopes[0]).value==values[1]
        assert counter.ref in project(data,scopes[0]).competing_refs
        assert project(data,scopes[0],time=EARLIER).value==values[0]
        assert project(data,scopes[1]).value==values[1]
    return output


def judge(rows,conditions,*,min_roots=4):
    return conditional_trajectory(rows,conditions=conditions,as_of=AT,enabled=True,
                                  visible=lambda _:True,recheck=lambda:True,min_roots=min_roots,
                                  scan_limit=128,prior_alpha=1,prior_beta=1)


def ability_trials():
    output = []
    for seed,test_seed in zip(SEEDS,HELD_OUT):
        rng, evaluation = Random(seed), Random(test_seed)
        scope = ProfileScope(f"synthetic-{seed}", "personal", (("task","code_review"),))
        base = TaskConditions(scope,"review","guided-checklist","tool-v1","unassisted","rubric-v1")
        conditions = (base,replace(base,assistance="guided"),replace(base,tool_version="tool-v2"))
        probabilities = (.30,.85,.62)
        samples = []
        for j,(condition,p) in enumerate(zip(conditions,probabilities)):
            for i in range(14):
                ref=f"{j}-{i}"
                samples.append(Attempt(ref,ref,condition,"success" if rng.random()<p else "failure",
                                       EARLIER,EARLIER,"execution",(f"e-{ref}",)))
            samples.append(replace(samples[-1],ref=f"copy-{j}"))
            samples.append(Attempt(f"block-{j}",f"block-{j}",condition,"failure",EARLIER,EARLIER,
                                   "execution",(f"e-block-{j}",),("tool_unavailable",)))
        merged = [replace(row,conditions=base) for row in samples]
        pooled = judge(merged,base).posterior.probability
        for j,(condition,p) in enumerate(zip(conditions,probabilities)):
            est=judge(samples,condition)
            assert est.posterior.independent_groups==14 and len(est.excluded_refs)==1
            loss = Attempt(f"new-fail-{j}",f"new-fail-{j}",condition,"failure",AT,AT,
                           "execution",(f"e-new-{j}",))
            changed = judge(samples+[loss],condition)
            assert changed.posterior.probability < est.posterior.probability
            for other in conditions:
                if other != condition:
                    assert judge(samples+[loss],other).posterior == judge(samples,other).posterior
            outcomes = [evaluation.random()<p for _ in range(15)]
            output.append(dict(seed=seed,evaluation_seed=test_seed,condition=j,n=len(outcomes),
                               scoped_p=est.posterior.probability,pooled_p=pooled,
                               scoped_brier=mean((est.posterior.probability-y)**2 for y in outcomes),
                               pooled_brier=mean((pooled-y)**2 for y in outcomes)))
    return output


if __name__=="__main__":
    p=preference_trials()
    a=ability_trials()
    scope_summary={arm:dict(accuracy=mean(r[arm]==r["expected"] for r in p),
                              unknown_false_fill=sum(r["expected"] is None and r[arm] is not None for r in p))
                   for arm in ("scoped","pooled")}
    capability_summary={arm:mean(r[arm] for r in a) for arm in ("scoped_brier","pooled_brier")}
    report=dict(experiment="cca5-scoped-synthetic-v1",inputs_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                training_seeds=list(SEEDS),heldout_seeds=list(HELD_OUT),source="synthetic",approval="isolation_only",
                scope_summary=scope_summary,capability_summary=capability_summary,
                single_failure_trials=len(a), unchanged_other_condition_checks=2*len(a),
                preferences=p,capabilities=a)
    Path(sys.argv[1]).write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(dict(preference=scope_summary,capability=capability_summary),indent=2))
