"""CCA-8 E2–E5 comparisons against new, group-disjoint synthetic fixtures."""
from dataclasses import replace
from datetime import timedelta
from random import Random
from statistics import mean
from time import perf_counter_ns

from benchmark_cca3 import AT, POLICY, experience_fixture
from benchmark_cca4 import ACTIONS, CASES, COHORT, row as calibration_row
from cognitive_memory.cognition.change_detect import classify_change
from cognitive_memory.cognition.change_point_review import ChangeMonitor
from cognitive_memory.cognition.complementary_learning import induct
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord, project_preference
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.cognition.revision_proposals import prediction_review, schema_route
from cognitive_memory.cognition.selective_replay import ReplayDraft, replay
from cognitive_memory.events.segmentation import GaussianBOCPD
from cognitive_memory.metacognition.adaptive_control import Option, choose_action
from cognitive_memory.metacognition.calibration import calibration_metrics, fit_temperature, sigmoid
from cognitive_memory.metacognition.diagnostics import Action, Signals


def replay_trials(seeds):
    results=[]
    for seed in seeds:
        pairs=experience_fixture(seed)
        observations={v.observation_ref:v for v,_ in pairs}
        expected={("focus","valid-a"),("small","valid-b")}
        counters={v.origin for v,_ in pairs if not v.supports}
        for mode in ("immediate","full","scan8","tag8","fair8","fair_no_tag8"):
            start=perf_counter_ns()
            if mode=="immediate":
                out=[x for v,_ in pairs for x in induct([v],as_of=AT,min_independent_support=1,max_observations=1)]
                cost=len(pairs)
                selected=[j for _,j in pairs]
            else:
                if mode in ("full","scan8"):
                    selected=[j for _,j in (pairs if mode=="full" else pairs[:8])]
                    cost=len(selected)
                else:
                    policy=replace(POLICY,fair=mode!="tag8",weights={} if mode=="fair_no_tag8" else POLICY.weights)
                    jobs={j.ref:j for _,j in pairs}
                    round=replay(jobs.values(),policy,visible=lambda _:True,lease_current=lambda:True,
                                 executor=lambda j:ReplayDraft(j.ref,"cca8"))
                    selected=[jobs[d.source] for d in round.drafts]
                    cost=round.spent
                out=induct([observations[j.ref] for j in selected],as_of=AT,min_independent_support=2,max_observations=40)
            obtained={(r.scope,r.pattern) for r in out}
            retained={ref for r in out for ref in r.counter_origins}
            served={j.group for j in selected}
            results.append(dict(seed=seed,mode=mode,omission=len(expected-obtained)/len(expected),
                                false_generalization=len(obtained-expected)/max(1,len(obtained)),
                                counter_retention=len(retained&counters)/len(counters),
                                group_unserved=len({"focus","small","noise"}-served),
                                cost=cost,ms=(perf_counter_ns()-start)/1e6))
    return results


def revision_trials(seeds):
    fixtures=(
        ("stable","DEFER",False,False,True,True,False,False),
        ("same","MERGE",False,True,True,True,False,False),
        ("scope_change","UPDATE",True,True,True,True,True,False),
        ("novel","CREATE",False,True,True,True,False,True),
        ("temporal_unknown","DEFER",False,True,True,None,False,False),
        ("wrong_entity","DEFER",False,True,False,True,False,False),
        ("outlier","DEFER",False,True,True,True,False,False),
        ("counter","DEFER",True,True,True,True,True,False),
    )
    output=[]
    for seed in seeds:
        rng=Random(seed)
        for name,expected,corrected,large,entity,valid,scope_change,novel in fixtures:
            old="fixture sample storage reading stable window"
            value=rng.gauss(0,.25)+(5 if large else 0)
            new=(old+" 不是") if corrected else (f"{old} adjusted {value:.2f}" if large else old)
            originals=(old,new)
            support=frozenset({"a"}) if name=="outlier" else frozenset({"a","b"})
            counter=frozenset({"c"}) if name=="counter" else frozenset()
            gate=prediction_review(correction=corrected,observation=value,prediction=0,variance=.25,
                                   calibrated_model="synthetic-normal-v1",max_nll=4)
            lexical=classify_change(new,old)["change_type"] in ("corrects","evolves")
            for mode in ("lexical","error_gate","four_route","without_time_guard"):
                start=perf_counter_ns()
                if mode=="lexical":
                    actual="UPDATE" if lexical else "DEFER"
                elif mode=="error_gate":
                    actual="UPDATE" if gate else "DEFER"
                elif not gate:
                    actual="DEFER"
                else:
                    actual=schema_route(target=None if novel else "s",entity_compatible=entity,
                                        time_compatible=True if mode=="without_time_guard" else valid,
                                        novel=novel,applicability_changed=scope_change,support=support,
                                        counter=counter,refs=("source-a","source-b"),min_support=2,
                                        loss_notes=("retain both independent sources",)).route
                output.append(dict(seed=seed,mode=mode,fixture=name,
                                   expected=expected,actual=actual,correct=int(actual==expected),
                                   false_revision=int(expected=="DEFER" and actual!="DEFER"),
                                   missed=int(expected!="DEFER" and actual=="DEFER"),
                                   wrong_merge=int(actual=="MERGE" and expected!="MERGE"),
                                   original_changed=int(originals!=(old,new)),ms=(perf_counter_ns()-start)/1e6))
    return output


def metacognitive_trials(development, frozen):
    fit=[calibration_row(i) for i in development]
    model=fit_temperature(fit,cohort=COHORT,min_groups=20,min_scale=.05,max_scale=2)
    outcomes=[calibration_row(i) for i in frozen]
    quality={name:{key:value for key,value in calibration_metrics(
        outcomes,cohort=COHORT,bins=8,calibrator=cal).items() if key in ("brier","ece")}
        for name,cal in (("uncalibrated",None),("temperature",model))}
    rows=[]
    for seed in frozen:
        rng=Random(seed+43000)
        case=rng.choice(tuple(CASES))
        patch,remedy=CASES[case]
        signals=replace(Signals(True,True,True),**patch)
        logit=calibration_row(seed).logit
        risk=1-model.predict(logit,requested=COHORT)
        probe_draw, outcome_draw=rng.random(),rng.random()
        allow=lambda _: signals.permitted is True
        for mode in ("fixed","adaptive","diagnosis"):
            start=perf_counter_ns()
            options=(Option(Action.VERIFY,2,.5),) if mode=="fixed" else tuple(
                Option(action,2,(.1+risk)*factor)
                for action,factor in zip(ACTIONS,(.65,.90,1.0,.86,.80,1.1)))
            first=choose_action(signals,options,budget=2,cost_per_unit=0,estimated_answer_risk=risk,
                                max_answer_risk=1,authorized=allow,recheck=lambda:True,use_diagnosis=mode=="diagnosis")
            fixed=first.action==remedy and probe_draw<.82
            assessment=.15 if fixed else risk
            follow=choose_action(Signals(True,True,True) if fixed else signals,(),
                                 budget=0,cost_per_unit=0,estimated_answer_risk=assessment,max_answer_risk=1,
                                 authorized=allow,recheck=lambda:True)
            assert first.cost==(0 if case in ("resource","denied") else 2)
            rows.append(dict(seed=seed,mode=mode,case=case,cost=first.cost,resolved=int(fixed),
                             eligible=follow.action is Action.ANSWER,risk=assessment,
                             wrong=int(outcome_draw < (.15 if fixed else min(.95,1-sigmoid(logit/2.5)+.19*(remedy is not None)))),
                             ms=(perf_counter_ns()-start)/1e6))
    return rows,quality


def preference_trials(seeds):
    rows=[]
    for seed in seeds:
        rng=Random(seed)
        at=AT + timedelta(days=1)
        scopes=[ProfileScope(f"synthetic-{seed}","personal",(("context",c),)) for c in ("a","b","missing")]
        first=seed%2==0
        truth=(not first,not first,None)
        # Context a changes persistently. Context b has a single late anomaly.
        levels=((first,)*12+(not first,)*6, (not first,)*17+(first,))
        records=[]
        changes={}
        for index, values in enumerate(levels):
            monitor=ChangeMonitor(GaussianBOCPD(hazard=.05,prior_mean=0,prior_variance=9,
                                               noise_variance=.25,max_run=40),
                                  reference=1 if values[0] else -1,distance=1.0,threshold=.5,sustained_count=3)
            for step,value in enumerate(values):
                ref=f"e5-{seed}-{index}-{step}"
                observed_at=AT+timedelta(minutes=step)
                records.append(PreferenceRecord(ref,ref,scopes[index],"detail","brief","observed_behavior",value,observed_at))
                if step==13:
                    records.append(replace(records[-1],ref=f"{ref}-copy"))
                boundary=monitor.update(ref,(1 if value else -1)+rng.gauss(0,.05))
                if boundary and boundary.classification=="sustained":
                    changes[index]=next(r.recorded_at for r in records if r.ref==boundary.trigger_ref)
        n_true=sum(1 for r in records if r.supports and not r.ref.endswith("-copy"))
        pooled=(n_true+1)/38
        for i, scope in enumerate(scopes):
            for mode in ("static","scoped","scoped_change"):
                observed=records if mode!="scoped_change" or i not in changes else [
                    r for r in records if r.scope!=scope or r.recorded_at>=changes[i]]
                view=project_preference(observed,scope=scope,topic="detail",as_of=at,enabled=True,min_roots=2,
                                        scan_limit=64,visible=lambda _:True,recheck=lambda:True)
                evidence=next(iter(view.evidence),None)
                positives=len(evidence.supporting_roots) if evidence else 0
                negatives=len(evidence.counter_roots) if evidence else 0
                probability=(pooled if mode=="static" else
                             (positives+1)/(positives+negatives+2) if evidence else None)
                guess=probability>.5 if probability is not None else None
                expected=truth[i]
                rows.append(dict(seed=seed,mode=mode,context=i,expected=expected,probability=probability,
                                 correct=int(guess==expected),negative_transfer=int(i==2 and guess is not None),
                                 brier=(probability-float(expected))**2 if expected is not None and probability is not None else None,
                                 inferred_not_declared=int(view.status!="declared")))
        # Explicit correction is independent from the behavioral forecast.
        a=scopes[0]
        old=PreferenceRecord(f"old-{seed}",f"old-{seed}",a,"detail","detailed","user_statement",True,AT)
        correction=PreferenceRecord(f"fix-{seed}",f"fix-{seed}",a,"detail","brief","user_statement",True,at,replaces=old.ref)
        view=project_preference([old,correction],scope=a,topic="detail",as_of=at,enabled=True,min_roots=2,
                                scan_limit=8,visible=lambda _:True,recheck=lambda:True)
        assert view.status=="declared" and view.value=="brief"
    return rows
