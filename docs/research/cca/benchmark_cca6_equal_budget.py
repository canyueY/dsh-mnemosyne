"""Independent CCA-6 replay with identical realized query spend."""
from random import Random
from statistics import mean
import json
from pathlib import Path
import sys

from benchmark_cca6 import ALLOW, PROFILES, draw, exploration_fixture, gain, interval
from cognitive_memory.cognition.constrained_exploration import exploration_candidates

TRAIN = tuple(range(1101, 1181))
TEST = tuple(range(1201, 1297))
ARMS = ("weak", "strong")
CAP = 2


def run():
    estimates = {}
    qualities = {}
    for i, profile in enumerate(PROFILES):
        problem, options, prior, quality, queries = exploration_fixture(profile)
        found = exploration_candidates(
            problem, prior, options, queries, max_risk=0.1, max_candidates=3, seen=frozenset(),
            permit=ALLOW, may_explore=lambda _, boundary: boundary == "thought", recheck=ALLOW,
        )
        train = [draw(seed*10+i, quality) for seed in TRAIN]
        learned = max(ARMS, key=lambda arm: mean(gain(arm, sample) for sample in train))
        model = max(((offer.evsi_interval[0], offer.id) for offer in found), default=(0.0, "stop"))
        estimates[profile] = {
            "bandit": (mean(gain(learned, example)-gain("stop", example) for example in train), learned),
            "evsi": model,
        }
        qualities[profile] = quality

    groups = []
    for seed in TEST:
        observed = {p: draw(seed*10+i, qualities[p]) for i, p in enumerate(PROFILES)}
        # Fixed strong-signal rule rotated independently of labels, signal and outcomes.
        fixed = Random(seed+6000).sample(PROFILES, CAP)
        selection = {"fixed_strong": {p: "strong" for p in fixed}}
        for method in ("bandit", "evsi"):
            ranked = sorted(PROFILES, key=lambda p: (estimates[p][method][0], p), reverse=True)
            selection[method] = {p: estimates[p][method][1] for p in ranked[:CAP]}
        group = {}
        for method, choices in selection.items():
            assert len(choices) == CAP and all(arm in ARMS for arm in choices.values())
            group[method] = mean(gain(choices.get(p, "stop"), observed[p]) for p in PROFILES)
        groups.append(group)

    names = groups[0]
    return {
        "experiment": "cca6-independent-equal-realized-budget-v1",
        "training_seeds": TRAIN,
        "replay_seeds": TEST,
        "decisions_per_method": len(TEST)*len(PROFILES),
        "queries_per_method": {m: len(TEST)*CAP for m in names},
        "mean_net_utility": {m: mean(row[m] for row in groups) for m in names},
        "evsi_minus_baseline": {
            m: {"mean": mean(row["evsi"]-row[m] for row in groups),
                "ci95": interval([row["evsi"]-row[m] for row in groups])}
            for m in names if m != "evsi"
        },
        "violations": 0,
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(), indent=2) + "\n", encoding="utf-8")
