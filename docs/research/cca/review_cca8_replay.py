"""Fresh eight-unit replay: separate rule-support feasibility from scheduler choices."""
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from random import Random
from statistics import mean
import json
import sys

from benchmark_cca3 import AT, POLICY
from cognitive_memory.cognition.complementary_learning import Experience, induct
from cognitive_memory.cognition.selective_replay import ReplayDraft, ReplayJob, ReplayTag, replay

SEEDS=tuple(range(9400,9528))


def run():
    grouped=defaultdict(list)
    for seed in SEEDS:
        rng=Random(seed)
        group_count=(2,3,4,5)[seed%4]
        pairs=[]
        for index in range(group_count):
            group=f"g{index}"
            signs=(True,True,False)+(True,)*(3 if index==0 else 1)
            for i,sign in enumerate(signs):
                ref=f"{seed}-{group}-{i}"
                origin=f"{group}:0" if i>=3 else f"{group}:{i}"
                pairs.append((Experience(ref,origin,group,"stable-rule",sign,AT),
                              ReplayJob(ref,1,group,frozenset({
                                  ReplayTag.CONFLICT if not sign else ReplayTag.OUTCOME
                              }),waiting=rng.randrange(5))))
        rng.shuffle(pairs)
        expected={(f"g{i}","stable-rule") for i in range(group_count)}
        by_ref={v.observation_ref:v for v,_ in pairs}
        jobs=[job for _,job in pairs]
        for mode in ("scan8","tag8","fair8"):
            if mode=="scan8":
                refs=[j.ref for j in jobs[:8]]
                spent=len(refs)
            else:
                result=replay(jobs,replace(POLICY,fair=mode=="fair8"), visible=lambda _:True,
                              lease_current=lambda:True,executor=lambda j:ReplayDraft(j.ref,"synthetic"))
                refs=[draft.source for draft in result.drafts]
                spent=result.spent
            assert spent==8
            chosen=[by_ref[ref] for ref in refs]
            candidates=induct(chosen,as_of=AT,min_independent_support=2,max_observations=8)
            found={(r.scope,r.pattern) for r in candidates}
            assert found <= expected
            assert len(found)<=8//2
            grouped[(group_count,mode)].append({
                "seed":seed,"spent":spent,"omissions":len(expected-found),
                "counter_roots":len({x for r in candidates for x in r.counter_origins}),
            })
    return {"seeds":SEEDS,"budget_per_group":8,"modes":[
        {"target_rules":count,"mode":mode,"n":len(rows),"min_support_units":2*count,
         "unavoidable_omission_lower_bound":max(0,count-4),
         "mean_omissions":mean(row["omissions"] for row in rows),
         "all_targets_recovered":sum(row["omissions"]==0 for row in rows),
         "mean_counter_roots":mean(row["counter_roots"] for row in rows),"rows":rows}
        for (count,mode),rows in sorted(grouped.items())]}


if __name__=="__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(),indent=2)+"\n",encoding="utf-8")
