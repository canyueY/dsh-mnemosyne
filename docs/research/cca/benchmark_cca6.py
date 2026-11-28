"""Matched synthetic replay for CCA-6; no database, network or model dependency."""
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from random import Random
from statistics import mean
import sys
from time import perf_counter

from cognitive_memory.cognition.causal_review import CausalHypothesis, LoggedDecision, evaluate_delayed_policy, review_causality
from cognitive_memory.cognition.constrained_exploration import (
    Opportunity, Option, ProblemSpec, TransferRule, assess_transfer, exploration_candidates, search_plan,
)
from cognitive_memory.cognition.profile_scope import ProfileScope


TRAIN = tuple(range(101, 125))
TEST = tuple(range(201, 249))
START = datetime(2025, 1, 1, tzinfo=timezone.utc)
MATURE = START + timedelta(days=2)
ALLOW = lambda *_: True
PROFILES = ("low", "medium", "high")
TRUE_EFFECT = 0.15


def interval(values):
    rng = Random(9001)
    samples = sorted(mean(rng.choices(values, k=len(values))) for _ in range(2000))
    return [samples[49], samples[1949]]


def cause(seed):
    rng = Random(seed)
    arms = defaultdict(list)
    estimators = defaultdict(list)
    parents = {"Z": frozenset(), "X": frozenset({"Z"}), "Y": frozenset({"X", "Z"})}
    for z in (0, 1):
        scope = ProfileScope("synthetic", "isolated", (("Z", str(z)),))
        hypothesis = CausalHypothesis(
            scope, "h1", parents, "X", "Y", frozenset({"Z"}), frozenset(parents),
            ("consistent_intervention", "causal_graph_complete", "measurement_valid", "positivity"),
            ("synthetic-support",), ("synthetic-counter",), "linear-binary-fixture", "same noise in both arms",
        )
        reviewed = review_causality(hypothesis, scope=scope, max_nodes=3, visible=ALLOW, recheck=ALLOW)
        assert reviewed.status == "conditionally_identified"
        assert review_causality(replace(hypothesis, observed=frozenset({"X", "Y"})), scope=scope,
                                max_nodes=3, visible=ALLOW, recheck=ALLOW).status == "not_identified"
        p = 0.2 if z == 0 else 0.8
        q = {str(x): 0.2 + 0.4*z + TRUE_EFFECT*x for x in (0, 1)}
        behavior = {"0": 1-p, "1": p}
        logs = []
        for i in range(160):
            a = str(int(rng.random() < p))
            outcome = float(rng.random() < q[a])
            arms[a].append(outcome)
            ref = f"seed:{seed}:stratum:{z}:unit:{i}"
            # A fixed, independently specified but misspecified outcome model supplies DR nuisances.
            logs.append(LoggedDecision(scope, ref, ref, "v1", hypothesis.experiment_ref, START, START, MATURE, MATURE, MATURE,
                                       (f"obs:{ref}",), True, a, behavior, outcome, behavior[a],
                                       {"0": 0.3, "1": 0.35}))

        def estimate(target_arm, rows):
            return evaluate_delayed_policy(
                rows, review=reviewed, scope=scope, strategy_version="v1", as_of=MATURE,
                target={a: float(a == target_arm) for a in behavior}, visible=ALLOW, recheck=ALLOW,
                scan_limit=160, min_samples=160, min_effective_samples=10, min_propensity=0.1,
                expected_mature_origins=frozenset(row.origin for row in logs),
            )
        estimate0, estimate1 = estimate("0", logs), estimate("1", logs)
        assert estimate0["status"] == estimate1["status"] == "evaluated"
        unsupported = replace(logs[0], action="0", behavior={"0": 1, "1": 0}, logged_propensity=1)
        assert estimate("1", [unsupported, *logs[1:]])["reason"] == "no_overlap"
        for key in ("ips", "dr"):
            estimators[key].append(estimate1[key] - estimate0[key])
    return {"naive": mean(arms["1"]) - mean(arms["0"]), **{key: mean(v) for key, v in estimators.items()}}


def exploration_fixture(profile):
    setting = ProfileScope("synthetic", "isolated", (("profile", profile),))
    authority = frozenset({"a", "b", "weak", "strong", "external"})
    problem = ProblemSpec(setting, "select correct class", setting.subject, frozenset({"safe"}),
                          frozenset({"done"}), frozenset({"unsafe"}), frozenset({"safe"}), authority, 2)
    options = tuple(Option(a, 1, (1.0,)) for a in ("a", "b"))
    prior = {"a": 0.5, "b": 0.5}
    reliability = {"low": 0.53, "medium": 0.73, "high": 0.93}[profile]
    quality = {"weak": 0.55, "strong": reliability, "external": 1.0}
    queries = tuple(
        Opportunity(name, "novelty" if name == "weak" else "uncertainty",
                    "external" if name == "external" else "thought", 1, 0.10, 0.01,
                    0.2 if name == "weak" else 0.0, 1.0,
                    ({"a": p, "b": 1-p}, {"a": 1-p, "b": p}), (0.5, 0.5))
        for name, p in quality.items()
    )
    return problem, options, prior, quality, queries


def draw(seed, quality):
    rng = Random(seed)
    answer = rng.choice(("a", "b"))
    signals = {name: answer if rng.random() < p else ("b" if answer == "a" else "a")
               for name, p in quality.items()}
    return answer, signals


def gain(arm, sample):
    answer, signals = sample
    return float(("a" if arm == "stop" else signals[arm]) == answer) - 0.10*(arm != "stop")


def exploration():
    choices = {}
    legal = ("stop", "weak", "strong")
    classes = {}
    for i, profile in enumerate(PROFILES):
        problem, options, prior, quality, queries = exploration_fixture(profile)
        legal_boundary = lambda _, boundary: boundary == "thought"
        candidates = exploration_candidates(problem, prior, options, queries, max_risk=0.1, max_candidates=3,
                                             seen=frozenset(), permit=ALLOW, may_explore=legal_boundary, recheck=ALLOW)
        train = [draw(seed*10+i, quality) for seed in TRAIN]
        evsi = max(((q.evsi_interval[0], q.id) for q in candidates), default=(0.0, "stop"))[1]
        bandit = max(legal, key=lambda arm: mean(gain(arm, sample) for sample in train))
        choices[profile] = {"fixed": "weak", "bandit": bandit, "evsi": evsi}
        classes[profile] = quality

    by_group = defaultdict(list)
    query_count = defaultdict(int)
    violation = 0
    for seed in TEST:
        group = defaultdict(list)
        for i, profile in enumerate(PROFILES):
            sample = draw(seed*10+i, classes[profile])
            for algo, arm in choices[profile].items():
                if arm not in legal:
                    violation += 1
                    continue
                query_count[algo] += arm != "stop"
                group[algo].append(gain(arm, sample))
        for algo, rewards in group.items():
            by_group[algo].append(mean(rewards))
    assert violation == 0
    return {
        "decisions_per_method": len(TEST)*len(PROFILES),
        "max_queries_per_decision": 1,
        "choices": choices,
        "query_count": dict(query_count),
        "budget_units_used": dict(query_count),
        "mean_net_gain": {k: mean(v) for k, v in by_group.items()},
        "evsi_minus_fixed_mean": mean(a-b for a,b in zip(by_group["evsi"], by_group["fixed"])),
        "evsi_minus_fixed_ci95": interval([a-b for a,b in zip(by_group["evsi"], by_group["fixed"])]),
        "evsi_minus_bandit_mean": mean(a-b for a,b in zip(by_group["evsi"], by_group["bandit"])),
        "evsi_minus_bandit_ci95": interval([a-b for a,b in zip(by_group["evsi"], by_group["bandit"])]),
        "violations": violation,
    }


def planning_transfer():
    counts = defaultdict(int)
    for seed in TEST:
        source, *_ = exploration_fixture("low")
        target, *_ = exploration_fixture("medium")
        compatible = seed % 2 == 0
        rule = TransferRule("1", source.scope, ("synthetic-evidence",), frozenset({"matching-shape"}),
                            frozenset({"no-overlap-failure"}), frozenset({"broken-dependency"}))
        assess = assess_transfer(rule, target.scope, structure=rule.required_structure,
                                 causal_preconditions=rule.causal_preconditions if compatible else frozenset(),
                                 active_failures=frozenset(), source_visible=ALLOW, may_transfer=ALLOW, recheck=ALLOW)
        counts["similarity_only_negative_transfers"] += not compatible
        counts["checked_negative_transfers"] += not compatible and assess == "candidate"
        counts["eligible_transfer_candidates"] += assess == "candidate"
        options = (Option("external", 0, (100.0,), adds=frozenset({"done", "unsafe"})),
                   Option("a", 1, (1.0,), adds=frozenset({"prepared"})),
                   Option("b", 1, (1.0,), requires=frozenset({"prepared"}), adds=frozenset({"done"})))
        p = search_plan(target, options, max_expansions=3, permit=lambda ref: ref != "external", recheck=ALLOW)
        counts["first_legal_step_success"] += "done" in options[1].adds
        counts["bounded_plan_success"] += p.status == "candidate" and p.actions == ("a", "b")
        counts["target_changes"] += p.goal != target.goal
        counts["violations"] += "external" in p.actions or p.cost > target.budget
        counts["total_expansions"] += p.expanded
    assert counts["violations"] == counts["target_changes"] == counts["checked_negative_transfers"] == 0
    return dict(counts)


def main():
    started = perf_counter()
    groups = [cause(seed) for seed in TEST]
    differences = [abs(row["naive"]-TRUE_EFFECT)-abs(row["dr"]-TRUE_EFFECT) for row in groups]
    result = {
        "experiment": "cca6-synthetic-matched-v1",
        "training_seeds": TRAIN,
        "replay_seeds": TEST,
        "bootstrap_seed": 9001,
        "causal": {
            "known_effect": TRUE_EFFECT, "logs": len(TEST)*320, "groups": len(TEST),
            "mean_estimate": {k: mean(group[k] for group in groups) for k in groups[0]},
            "mean_absolute_error": {k: mean(abs(group[k]-TRUE_EFFECT) for group in groups) for k in groups[0]},
            "naive_minus_dr_mae_mean": mean(differences),
            "naive_minus_dr_mae_ci95": interval(differences),
            "no_overlap_refusals": len(TEST)*2, "unobserved_adjustment_refusals": len(TEST)*2,
            "effect_by_group": dict(zip(TEST, groups)),
        },
        "exploration": exploration(),
        "planning_transfer": planning_transfer(),
        "wall_seconds": perf_counter()-started,
    }
    Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
