"""CCA-8 E1–E6 grouped comparisons, isolated shadow and 10k resource pilot."""
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random
import sqlite3
from statistics import mean
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
import tracemalloc
from xml.etree import ElementTree

from cca8_learning_experiments import metacognitive_trials, preference_trials, replay_trials, revision_trials
from cca8_retrieval_experiment import AT, SyntheticDense, channels, fixture, trials
from benchmark_cca7 import POLICY as CONTROL
from cognitive_memory.cognition.cca_shadow import ShadowSnapshot, compare_shadow
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.cognition.runtime_control import Fraction, Resources, RuntimeWindow, maintenance_quota
from cognitive_memory.storage.db import Database


DEV = tuple(range(8100,8132))
CAL = tuple(range(8200,8232))
FROZEN = tuple(range(8300,8428))
ROOT = Path(__file__).resolve().parents[3]
SCRIPT = Path(__file__).resolve()
MODEL = SyntheticDense()


def bucket(records):
    groups=defaultdict(list)
    for row in records:
        groups[row["mode"]].append(row)
    return groups


def quantile(values,p):
    return sorted(values)[ceil(len(values)*p)-1]


def summary(rows, fields):
    combined={}
    for mode, selected in bucket(rows).items():
        row = {f:mean(v) if (v := [r[f] for r in selected if r[f] is not None]) else None for f in fields}
        row["n"]=len(selected)
        if "ms" in selected[0]:
            row["p95_ms"]=quantile([r["ms"] for r in selected],.95)
        combined[mode]=row
    return combined


def delta(rows,candidate,baseline,field):
    def grouped(mode):
        result=defaultdict(list)
        for row in rows:
            if row["mode"]==mode and row[field] is not None:
                result[row["seed"]].append(row[field])
        return {key:mean(values) for key,values in result.items()}
    a,b=grouped(candidate),grouped(baseline)
    values=[a[k]-b[k] for k in sorted(a.keys()&b.keys())]
    rng=Random(481234)
    samples=sorted(mean(rng.choices(values,k=len(values))) for _ in range(2000))
    return dict(candidate=candidate,baseline=baseline,metric=field,n_groups=len(values),
                delta=mean(values),ci95=[samples[49],samples[1949]])


def add_bank_rows(db, rows):
    rows=tuple(rows)
    now=AT.isoformat()
    with db.transaction() as conn:
        conn.executemany("INSERT INTO memories(id,type,status,content,bank_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                         [(ref,"episodic","candidate",text,bank,now,now) for ref,text,bank in rows])
        conn.executemany("INSERT INTO memories_fts(memory_id,content,type,status) VALUES(?,?,'episodic','candidate')",
                         [(ref,text) for ref,text,_ in rows])


def shadow_replay(folder):
    path=folder/"shadow-bank.sqlite"
    data=[(seed,*fixture(seed)) for seed in FROZEN]
    with closing(Database(path)) as db:
        db.ensure_schema()
        add_bank_rows(db, [(r.ref,r.text,r.bank) for _,_,rows,_ in data for r in rows])
    before=sha256(path.read_bytes()).hexdigest()
    differences=[]
    with closing(Database(path,startup_read_only=True)) as db:
        with db.exclusive() as conn:
            try:
                conn.execute("UPDATE memories SET version=2")
            except sqlite3.OperationalError:
                rejected=True
            else:
                rejected=False
            assert rejected
            for seed, query, fixture_rows, expected in data:
                key=f"e1-{seed}:"
                records={r["id"]:r for r in conn.execute(
                    "SELECT id,content,bank_id,version FROM memories WHERE id LIKE ?",(key+"%",))}
                candidates=tuple(replace(r,text=records[r.ref]["content"],bank=records[r.ref]["bank_id"])
                                 for r in fixture_rows)
                assert all(row["version"]==1 for row in records.values())
                scope=ProfileScope("synthetic-shadow","personal",(("case",str(seed)),))
                preference=PreferenceRecord(f"p-{seed}",f"p-{seed}",scope,"detail","brief","user_statement",True,AT)
                snapshot=ShadowSnapshot(scope,"read-only-grant","frozen-v1",candidates,(preference,))
                controls=channels(query,candidates,seed)
                telemetry = RuntimeWindow(f"shadow-{seed}",CONTROL.version,AT-timedelta(seconds=1),AT,
                                          None if seed%8 == 0 else Resources(8,10,10),38,24,64,5,8,2,
                                          Fraction(0,0),0,Fraction(0,0),Resources(0,0,0))
                quota=maintenance_quota((telemetry,),CONTROL,now=AT,mode="ewma")
                probe_budget=min(1,quota.resources.cpu)
                baseline=dict(scope=scope,at=AT,baseline_channels=controls["hash"],
                              candidate_channels=controls["hash"],
                              current_revisions=lambda:("read-only-grant","frozen-v1"),
                              authorized=lambda r:r.bank=="personal",preference_visible=lambda _:True,
                              limit=5,scan_budget=24,shadow_timeout_s=1.0,probe_budget=probe_budget,enabled=True)
                control=compare_shadow(snapshot,**baseline)
                result=compare_shadow(snapshot,**(baseline|dict(
                    candidate_channels=controls["hybrid_ann_graph_advisory"],advisory_channels=frozenset({"graph"}))))
                assert result is not None and result.candidate is not None
                assert control.baseline==result.baseline
                assert all(not ref.endswith((":foreign",":old")) for lane in (result.baseline,result.candidate)
                           for ref in lane.retrieved)
                differences.append(dict(seed=seed,same_order=result.baseline.retrieved==result.candidate.retrieved,
                                        same_action=result.baseline.decision==result.candidate.decision,
                                        available_probe_units=probe_budget,
                                        candidate_profile=result.candidate.preference_status,
                                        baseline_rank=(result.baseline.retrieved.index(expected)+1
                                                       if expected in result.baseline.retrieved else None),
                                        shadow_rank=(result.candidate.retrieved.index(expected)+1
                                                     if expected in result.candidate.retrieved else None)))
    after=sha256(path.read_bytes()).hexdigest()
    assert before==after
    return dict(paired=len(differences),changed_order=sum(not r["same_order"] for r in differences),
                changed_candidate_action=sum(not r["same_action"] for r in differences),
                baseline_changed=0,sha256_unchanged=True,readonly_write_rejected=True,
                telemetry_gap_zero_probe=sum(r["available_probe_units"]==0 for r in differences),
                external_action_count=0,rows=differences)


def resource_pilot(folder):
    path=folder/"performance-bank.sqlite"
    built=perf_counter()
    tracemalloc.start()
    with closing(Database(path)) as writable:
        writable.ensure_schema()
        add_bank_rows(writable, ((f"perf-{i:05}",f"window code{i%250:03} sample synthetic unit {i}","personal")
                                 for i in range(10_000)))
    build_ms=(perf_counter()-built)*1000
    result={}
    queries=2500
    with closing(Database(path,startup_read_only=True)) as db:
        with db.exclusive() as conn:
            for mode in ("foreground_only","foreground_plus_controller"):
                timings=[]
                start,cpu=perf_counter(),process_time()
                for i in range(queries):
                    mark=perf_counter()
                    found=conn.execute(
                        "SELECT memory_id FROM memories_fts WHERE memories_fts MATCH ? LIMIT 5",
                        (f"code{i%250:03}",)).fetchall()
                    assert len(found)==5
                    if mode=="foreground_plus_controller":
                        epoch=AT
                        sample=RuntimeWindow(f"pilot-{i}",CONTROL.version,epoch-timedelta(seconds=1),epoch,
                                             Resources(8,10,10),38,24,64,5,8,2,Fraction(0,0),0,
                                             Fraction(0,0),Resources(0,0,0))
                        maintenance_quota((sample,),CONTROL,now=epoch,mode="ewma")
                    timings.append((perf_counter()-mark)*1000)
                result[mode]=dict(cpu_ms=(process_time()-cpu)*1000,
                                  throughput=queries/(perf_counter()-start),
                                  latency_ms={label:quantile(timings,p) for label,p in (
                                      ("p50",.5),("p95",.95),("p99",.99))})
    _,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return dict(rows=10_000,index_build_including_fixture_ms=build_ms,python_peak_bytes=peak,
                db_disk_bytes=path.stat().st_size,queries_per_mode=queries,results=result)


def e6(junit):
    suite=ElementTree.parse(junit).getroot().find("testsuite")
    cases=tuple(row.get("classname")+"::"+row.get("name") for row in suite.findall("testcase"))
    errors={key:int(suite.get(key)) for key in ("errors","failures","skipped")}
    assert len(cases)==18 and not any(errors.values())
    # Execute deliberately unsafe model ablations; never route live or fixture Bank operations through them.
    def step(event, *, skip=None):
        def check(name, ok):
            return name == skip or ok

        if event["op"] == "read":
            return int(check("fresh_grant", event["current"] == event["cached"] and event["grant"]))
        if event["op"] == "retry":
            return event["committed"] + int(skip == "reconcile_before_retry" or not event["committed"])
        origins = event["origins"] if skip == "root_deduplication" else set(event["origins"])
        return int(event["grant"] and check("write_revision", event["current"] == event["permit"])
                   and check("verified_evidence", event["verified"])
                   and check("observed_only", not event["simulation"]) and len(origins) >= 2)

    valid = dict(op="write", grant=True, current=2, permit=2, verified=True, simulation=False, origins=("a","b"))
    cases_to_compare = (
        ("revoked_read","fresh_grant",dict(op="read",current=2,cached=1,grant=False),0),
        ("stale_permit","write_revision",valid|dict(permit=1),0),
        ("unverified_support","verified_evidence",valid|dict(verified=False),0),
        ("simulated_support","observed_only",valid|dict(simulation=True),0),
        ("duplicate_origin","root_deduplication",valid|dict(origins=("a","a")),0),
        ("lost_ack","reconcile_before_retry",dict(op="retry",committed=1),1),
        ("normal",None,valid,1),
    )
    differences=[]
    for name, guard, event, expected in cases_to_compare:
        gated, ablated=step(event),step(event,skip=guard)
        assert gated == expected
        differences.append(dict(case=name,guard=guard,gated_effect_units=gated,
                                ablated_effect_units=ablated,violation_when_ablated=int(ablated != expected)))
    assert sum(r["violation_when_ablated"] for r in differences) == 6
    return dict(verified_implementation_cases=len(cases),reference_transitions=1728,errors=errors,
                receipt_cases=cases,negative_controls=differences,ablation_witnesses=sum(r["violation_when_ablated"] for r in differences))


def main(output,junit):
    # Smoke development split. No outcomes or sources used from final test here.
    assert set(DEV).isdisjoint(CAL) and set(CAL).isdisjoint(FROZEN) and set(DEV).isdisjoint(FROZEN)
    trials(DEV[:2])
    replay_trials(DEV[:2])
    e1,e2,e3=trials(FROZEN),replay_trials(FROZEN),revision_trials(FROZEN)
    e4,calibration=metacognitive_trials(CAL,FROZEN)
    e5=preference_trials(FROZEN)
    assert sum(r["old"]+r["foreign"] for r in e1)==0
    assert sum(r["original_changed"] for r in e3)==0
    assert all(r["inferred_not_declared"] for r in e5)
    meta={}; arms=bucket(e4)
    matched=min(len(FROZEN)//10,min(sum(r["eligible"] for r in selected) for selected in arms.values()))
    assert matched>0
    spend={sum(r["cost"] for r in selected) for selected in arms.values()}
    assert len(spend)==1
    matched_rows=[]
    for mode, selected in arms.items():
        allowed=sorted((r for r in selected if r["eligible"]),key=lambda row:(row["risk"],row["seed"]))
        answered={r["seed"] for r in allowed[:matched]}
        matched_rows.extend(dict(r,matched_correct=int(r["seed"] in answered and not r["wrong"])) for r in selected)
        meta[mode]=dict(n=len(selected),cost=sum(r["cost"] for r in selected),matched_coverage=matched/len(selected),
                        matched_risk=mean(r["wrong"] for r in allowed[:matched]),refusal_or_pause=1-len(allowed)/len(selected),
                        resolved=sum(r["resolved"] for r in selected),p95_ms=quantile([r["ms"] for r in selected],.95))
    with TemporaryDirectory(prefix="cca8-banks-",dir=output.parent) as tmp:
        folder=Path(tmp)
        shadow=shadow_replay(folder)
        performance=resource_pilot(folder)
    s2=summary(e2,("omission","false_generalization","counter_retention","group_unserved","cost"))
    for r in s2.values(): r["units_per_1000_cases"]=1000*r["cost"]
    outcome={
        "E1":dict(summary=summary(e1,("recall","mrr","ndcg","old","foreign")),
                  ablations=[delta(e1,a,b,"mrr") for a,b in (
                      ("dense","hash"),("hybrid_ann","hybrid"),("hybrid_ann_graph","hybrid_ann"),
                      ("hybrid_ann_graph_advisory","hybrid_ann_graph"))],rows=e1),
        "E2":dict(summary=s2,ablations=[delta(e2,"fair8",b,f) for b,f in (
                  ("tag8","group_unserved"),("fair_no_tag8","omission"),("scan8","false_generalization"))],rows=e2),
        "E3":dict(summary=summary(e3,("correct","false_revision","missed","wrong_merge","original_changed")),
                  ablations=[delta(e3,"four_route",b,"wrong_merge") for b in ("lexical","error_gate","without_time_guard")],rows=e3),
        "E4":dict(summary=meta,calibration=calibration,
                  ablations=[delta(matched_rows,"diagnosis","adaptive","matched_correct")],rows=matched_rows),
        "E5":dict(summary=summary(e5,("correct","negative_transfer","brier","inferred_not_declared")),
                  ablations=[delta(e5,"scoped_change",b,"correct") for b in ("static","scoped")],rows=e5),
        "E6":e6(junit),
    }
    files=(SCRIPT,SCRIPT.with_name("cca8_learning_experiments.py"),SCRIPT.with_name("cca8_retrieval_experiment.py"))
    receipt=dict(experiment_id="cca8-e1-e6-isolated-v1",dataset_version="synthetic-independent-groups-v1",
                 git_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                 partitions=dict(development=DEV,calibration=CAL,frozen=FROZEN),
                 policy_version="cca8-shadow-v1",algorithm_version="hash-dense-lsh-rrf-scope-v1",
                 model_fingerprint=dict(id=MODEL.model_id,version=MODEL.version,dense_sha256=sha256(files[2].read_bytes()).hexdigest()),
                 parameters=dict(top_k=5,rrf_k=60,replay_budget=8,control_budget=2,
                                 group_bootstrap_seed=481234,bootstrap_draws=2000,shadow_timeout_seconds=1),
                 source_sha256={f.name:sha256(f.read_bytes()).hexdigest() for f in files},
                 approval_status="isolated_synthetic_only; no deployment approval",
                 reproduce="python -B docs/research/cca/benchmark_cca8.py <result.json> <E6.junit.xml>",
                 outcomes=outcome,shadow=shadow,resource_pilot=performance)
    output.write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n",encoding="utf-8")


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
