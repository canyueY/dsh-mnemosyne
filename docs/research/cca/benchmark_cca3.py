"""CCA-3 offline comparisons. Synthetic sources and fixed experimental parameters."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import pi, sin
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import perf_counter_ns

from cognitive_memory.cognition.change_detect import classify_change
from cognitive_memory.cognition.change_point_review import ChangeMonitor
from cognitive_memory.cognition.complementary_learning import Experience, induct
from cognitive_memory.cognition.revision_proposals import prediction_review, schema_route
from cognitive_memory.cognition.selective_replay import ReplayDraft, ReplayJob, ReplayPolicy, ReplayTag, replay
from cognitive_memory.events.segmentation import GaussianBOCPD

AT = datetime(2026, 11, 28, tzinfo=timezone.utc)
SEEDS = range(100, 132)
POLICY = ReplayPolicy("synthetic-v1", {ReplayTag.CONFLICT: 4, ReplayTag.CORRECTION: 3,
                                      ReplayTag.OUTCOME: 2, ReplayTag.GENERALIZATION: 1},
                      .1, .75, False, 8, 8, 40, 2, 3, 5)


def experience_fixture(seed):
    rng = Random(seed)
    items = []
    # Predominant groups can use budget on duplicates. Two legitimate rules
    # are judged on a separate held-out truth set that induction never sees.
    definitions = [
        ("focus", "valid-a", [True, True, True, True, False, True]),
        ("small", "valid-b", [True, True, False, True]),
        ("noise", "spurious", [True, True, False, False, False]),
    ]
    for group, pattern, signs in definitions:
        for i, sign in enumerate(signs):
            ref = f"{group}-{i}"
            root = f"{group}-{0 if i >= 2 and sign and group == 'focus' else i}"
            tag = (ReplayTag.CONFLICT if not sign else
                   ReplayTag.CORRECTION if group == "focus" else ReplayTag.OUTCOME)
            item = Experience(ref, root, group, pattern, sign, AT)
            items.append((item, ReplayJob(ref, 1, group, frozenset({tag}), waiting=rng.randrange(4))))
    rng.shuffle(items)
    return items


def replay_trials():
    output = []
    for seed in SEEDS:
        pairs = experience_fixture(seed)
        by_ref = {item.observation_ref: item for item, _ in pairs}
        jobs = [job for _, job in pairs]
        expected = {("focus", "valid-a"), ("small", "valid-b")}
        counters = {item.origin for item, _ in pairs if not item.supports}
        for method in ("immediate_no_replay", "full_scan", "tagged", "tagged_fair"):
            start = perf_counter_ns()
            if method == "immediate_no_replay":
                values = [rule for item, _ in pairs for rule in induct(
                    [item], as_of=AT, min_independent_support=1, max_observations=1)]
                cost = len(pairs)
            else:
                if method == "full_scan":
                    chosen = list(by_ref.values())
                    cost = len(chosen)
                else:
                    plan = replay(jobs, replace(POLICY, fair=method == "tagged_fair"),
                                  visible=lambda _: True, lease_current=lambda: True,
                                  executor=lambda j: ReplayDraft(j.ref, "isolated_replay"))
                    chosen = [by_ref[d.source] for d in plan.drafts]
                    cost = plan.spent
                values = induct(chosen, as_of=AT, min_independent_support=2, max_observations=40)
            elapsed = (perf_counter_ns()-start) / 1e6
            predicted = {(v.scope, v.pattern) for v in values}
            retained = {origin for val in values for origin in val.counter_origins}
            # For this toy fixture the held-out outcome labels are stable in
            # each scope. An out-of-scope rule is never counted as transfer.
            output.append(dict(seed=seed, method=method, cost=cost, ms=elapsed,
                               omission_rate=len(expected-predicted)/len(expected),
                               false_generalization=len(predicted-expected)/max(1,len(predicted)),
                               counter_retention=len(retained & counters)/len(counters),
                               holdout_rule_f1=2*len(expected & predicted)/(len(expected)+len(predicted))))
    return output


def revision_trials():
    rows = []
    for seed in SEEDS:
        rng = Random(seed)
        for case in ("stable", "shift", "correction", "outlier"):
            y = rng.gauss(0, .5) + (5 if case in {"shift", "outlier"} else 0)
            expected = case in {"shift", "correction"}
            # Current lexical mechanism is a deliberately separate baseline:
            # a rendered correction exposes textual negation, residuals do not.
            old = "sample reading temperature stable window verified"
            new = old if case == "stable" else (
                "sample reading temperature stable 不是" if case=="correction"
                else f"sample reading temperature changed {y:.2f}")
            lexical = classify_change(new, old)["change_type"] in {"corrects", "evolves"}
            proposed = prediction_review(correction=case=="correction", observation=y, prediction=0,
                                         variance=.25, calibrated_model="synthetic-normal-v1", max_nll=4)
            for method, review in (("lexical_baseline", lexical), ("error_gate", proposed is not None)):
                rows.append(dict(seed=seed, case=case, method=method, expected=expected, review=review,
                                 false_review=int(review and not expected), missed_review=int(expected and not review)))
    return rows


def route_trials():
    base = dict(target="schema", entity_compatible=True, time_compatible=True, novel=False,
                applicability_changed=False, support=frozenset({"src1", "src2"}), counter=frozenset(),
                refs=("obs-a", "obs-b"), min_support=2, loss_notes=("retain both source records",))
    fixtures = [
        ("same", {}, "MERGE"), ("scope_change", {"applicability_changed":True}, "UPDATE"),
        ("new", {"target":None,"novel":True}, "CREATE"),
        ("wrong_entity", {"entity_compatible":False}, "DEFER"),
        ("unknown_time", {"time_compatible":None}, "DEFER"),
        ("counter", {"counter":frozenset({"refute"})}, "DEFER"),
        ("repeated_origin", {"support":frozenset({"src1"})}, "DEFER"),
        ("missing_loss", {"loss_notes":()}, "DEFER"),
    ]
    return [dict(case=kind, expected=expected, actual=schema_route(**(base|updates)).route)
            for kind, updates, expected in fixtures]


def change_trials():
    results = []
    for seed in SEEDS:
        rng = Random(seed)
        for case in ("stable", "abrupt", "gradual", "periodic", "transient", "context"):
            detector = GaussianBOCPD(hazard=.05, prior_mean=0, prior_variance=9, noise_variance=.25, max_run=64)
            monitor = ChangeMonitor(detector, reference=0, distance=2, threshold=.5, sustained_count=3)
            events = []
            for i in range(60):
                t = i-20
                level = 0
                if t >= 0:
                    level = {"stable":0,"abrupt":5,"gradual":min(t*.25, 5),
                             "periodic":3*sin(t*pi/5),"transient":5 if t==0 else 0,"context":0}[case]
                outcome = monitor.update(str(i), level+rng.gauss(0,.2), context_switched=case=="context" and t==0)
                if outcome:
                    events.append((i,outcome.classification))
            sustained = [i for i, kind in events if kind=="sustained"]
            results.append(dict(seed=seed,case=case,events=events,
                                detection_delay=sustained[0]-20 if sustained else None))
    return results


def summarize(items, group, fields):
    return {key:{field:mean(row[field] for row in items if row[group]==key) for field in fields}
            for key in sorted({row[group] for row in items})}


if __name__ == "__main__":
    replays = replay_trials()
    revisions = revision_trials()
    routes = route_trials()
    changes = change_trials()
    coverage = {name:sum(r["detection_delay"] is not None for r in changes if r["case"]==name)
                for name in sorted({r["case"] for r in changes})}
    report = dict(experiment_id="cca3-synthetic-v1", fixture_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  seeds=list(SEEDS), policy_version=POLICY.version, sample_unit="independent random seed",
                  approval_status="isolated research only", replay=replays, revision=revisions, routes=routes,
                  change_points=changes, sustained_by_case=coverage,
                  replay_summary=summarize(replays,"method",("cost","ms","omission_rate","false_generalization","counter_retention","holdout_rule_f1")),
                  revision_summary=summarize(revisions,"method",("false_review","missed_review")))
    assert all(row["expected"]==row["actual"] for row in routes)
    Path(sys.argv[1]).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({k:report[k] for k in ("replay_summary","revision_summary","sustained_by_case")},indent=2))
