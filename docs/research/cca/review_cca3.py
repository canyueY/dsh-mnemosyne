"""Independent CCA-3 review. Synthetic only, fixed protocol before evaluation."""
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from math import pi, sin
from pathlib import Path
from random import Random
from statistics import mean, median
import hashlib
import json
import sys

from benchmark_cca3 import experience_fixture, POLICY
from cognitive_memory.cognition.change_point_review import ChangeMonitor
from cognitive_memory.cognition.complementary_learning import induct
from cognitive_memory.cognition.selective_replay import ReplayDraft, replay
from cognitive_memory.events.segmentation import GaussianBOCPD

AT = datetime(2026, 11, 28, tzinfo=timezone.utc)
SEEDS = range(300, 364)
BUDGET = 8
WARMUP = 24
WINDOW = 16
PERIOD = 8
SLOPE_MIN = .12
CONFIRM_WINDOWS = 3


def review_replay():
    rows = []
    for seed in SEEDS:
        fixture = experience_fixture(seed)
        data = {row.observation_ref: row for row, _ in fixture}
        expected = {("focus", "valid-a"), ("small", "valid-b")}
        counter_roots = {row.origin for row in data.values() if not row.supports}
        for label in ("sequential", "tagged", "tagged_fair"):
            if label == "sequential":
                refs = list(data)[:BUDGET]
            else:
                plan = replay((job for _, job in fixture), replace(POLICY, budget=BUDGET, max_jobs=BUDGET,
                                                                   fair=label=="tagged_fair"),
                              visible=lambda _: True, lease_current=lambda: True,
                              executor=lambda j: ReplayDraft(j.ref, "review"))
                assert plan.spent == BUDGET
                refs = [draft.source for draft in plan.drafts]
            assert len(refs) == len(set(refs)) == BUDGET
            chosen = [data[ref] for ref in refs]
            result = induct(chosen, as_of=AT, min_independent_support=2, max_observations=BUDGET)
            got = {(rule.scope, rule.pattern) for rule in result}
            retained = set().union(*(rule.counter_origins for rule in result))
            rows.append(dict(seed=seed, algorithm=label, processed=len(refs), selected=refs,
                             groups=len({r.scope for r in chosen}), omitted=len(expected-got)/len(expected),
                             false_rules=len(got-expected),
                             counter_selected=len({r.origin for r in chosen if not r.supports})/len(counter_roots),
                             counter_retained=len(retained & counter_roots)/len(counter_roots)))
    return rows


def trend_flags(values, *, period=None):
    votes = 0
    for end in range(WARMUP, len(values)):
        centered = values[end-WINDOW+1:end+1]
        if period is None:
            midpoint = (WINDOW-1)/2
            trend = sum((i-midpoint)*v for i,v in enumerate(centered)) / sum((i-midpoint)**2 for i in range(WINDOW))
        else:
            # Compare equal phases on two adjacent cycles. Only the configured
            # period cancels; this is not a period discovery algorithm.
            trend = mean((b-a)/period for a,b in zip(centered[:-period], centered[period:]))
        votes = votes+1 if abs(trend) >= SLOPE_MIN else 0
        if votes == CONFIRM_WINDOWS:
            return end
    return None


def change_trials():
    rows = []
    for seed in SEEDS:
        for case in ("stable", "drift", "periodic_p8", "periodic_p11", "abrupt"):
            rng = Random(seed)
            model = GaussianBOCPD(hazard=.05, prior_mean=0, prior_variance=9, noise_variance=.25, max_run=64)
            baseline = ChangeMonitor(model, reference=0, distance=2, threshold=.5, sustained_count=3)
            found = None
            values = []
            phase = rng.uniform(0, 2*pi)
            slope = rng.uniform(.14, .24)
            period = 8 if case=="periodic_p8" else 11
            for i in range(96):
                since = i-WARMUP
                level = 0
                if since >= 0:
                    if case=="drift":
                        level = min(since*slope, 7)
                    elif case.startswith("periodic"):
                        level = 3*sin(2*pi*since/period+phase)
                    elif case=="abrupt":
                        level = 5
                value = level+rng.gauss(0,.2)
                values.append(value)
                event = baseline.update(str(i), value)
                if i >= WARMUP and found is None and event and event.classification=="sustained":
                    found = i
            for name,index in (("bocpd_sustained",found),("window_trend",trend_flags(values)),
                               ("phase_matched_trend",trend_flags(values,period=PERIOD))):
                rows.append(dict(seed=seed,case=case,algorithm=name,flag=index is not None,
                                 delay=None if index is None else index-WARMUP))
    return rows


if __name__ == "__main__":
    replay_rows = review_replay()
    change_rows = change_trials()
    replay_summary = {}
    for name in sorted({r["algorithm"] for r in replay_rows}):
        group = [r for r in replay_rows if r["algorithm"]==name]
        replay_summary[name] = {field:mean(r[field] for r in group) for field in
                                ("processed","groups","omitted","false_rules","counter_selected","counter_retained")}
    change_summary = {}
    for name in sorted({r["algorithm"] for r in change_rows}):
        change_summary[name] = {}
        for case in sorted({r["case"] for r in change_rows}):
            flags = [r["delay"] for r in change_rows if r["algorithm"]==name and r["case"]==case and r["flag"]]
            change_summary[name][case] = dict(flags=len(flags), median_delay=median(flags) if flags else None)
    rec = dict(experiment="cca3-independent-v1", seeds=list(SEEDS), budget=BUDGET,
               fixture_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               trend=dict(warmup=WARMUP,window=WINDOW,period=PERIOD,slope_min=SLOPE_MIN,confirm=CONFIRM_WINDOWS),
               replay_summary=replay_summary, change_summary=change_summary, replay=replay_rows, change=change_rows)
    assert all(r["processed"]==8 for r in replay_rows)
    assert all(len([r for r in change_rows if r["algorithm"]==a and r["case"]==b])==len(SEEDS)
               for a in change_summary for b in change_summary[a])
    Path(sys.argv[1]).write_text(json.dumps(rec,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
    print(json.dumps(dict(replay=replay_summary,change=change_summary),indent=2))
