"""Deterministic CCA-2 mechanism comparisons on generated data only."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from math import exp, log, pi
from pathlib import Path
from random import Random
from statistics import mean, median, pvariance
import sys
from time import perf_counter_ns

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.events.episodes import EventSample, episodes
from cognitive_memory.events.segmentation import GaussianBOCPD
from cognitive_memory.retrieval.authorized_graph import personalized_pagerank
from cognitive_memory.retrieval.cca_hybrid import Candidate, embedding_channel, lexical_channel, rank_authorized
from cognitive_memory.retrieval.semantic import HashNgramEmbedding

AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
PARAMETERS = dict(hazard=.04, prior_mean=0, prior_variance=9, noise_variance=.36, max_run=128)


def sequence(seed, shift):
    rng = Random(seed)
    boundaries = {rng.randint(15, 30), rng.randint(48, 69)}
    values = []
    level = 0
    for i in range(90):
        if i in boundaries:
            level = shift if level == 0 else -shift
        values.append(level + rng.gauss(0, .6))
    return values, boundaries


def differences(values):
    return [abs(b - a) for a, b in zip(values, values[1:])]


def score(predicted, expected, n):
    f1 = 2 * len(predicted & expected) / (len(predicted) + len(expected))
    # WindowDiff using half the average reference segment length.
    k = max(1, round(n / (2 * (len(expected) + 1))))
    pp = [0] * (n + 1)
    ep = pp.copy()
    for i in range(n):
        pp[i + 1] = pp[i] + (i in predicted)
        ep[i + 1] = ep[i] + (i in expected)
    diff = sum(pp[i+k+1] - pp[i+1] != ep[i+k+1] - ep[i+1] for i in range(n-k))
    return f1, diff / (n-k)


def fit():
    train = [sequence(seed, 3) for seed in range(24)]
    threshold = max((step / 4 for step in range(1, 33)),
                    key=lambda t: mean(score({i for i, x in enumerate(differences(v), 1) if x >= t}, b, len(v))[0]
                                       for v, b in train))
    emissions = [[], []]
    transitions = [[1, 1], [1, 1]]
    for values, boundaries in train:
        prev = 0
        for i, x in enumerate(differences(values), 1):
            state = int(i in boundaries)
            transitions[prev][state] += 1
            emissions[state].append(x)
            prev = state
    return threshold, [(mean(x), max(pvariance(x), 1e-8)) for x in emissions], [
        [cell / sum(row) for cell in row] for row in transitions
    ]


def hmm(values, emissions, transitions):
    posterior = (1.0, 0.0)
    boundaries = set()
    for i, x in enumerate(differences(values), 1):
        weights = []
        for state, (mu, variance) in enumerate(emissions):
            prior = sum(posterior[j] * transitions[j][state] for j in (0, 1))
            weights.append(log(prior) - .5 * (log(2 * pi * variance) + (x - mu) ** 2 / variance))
        top = max(weights)
        masses = [exp(w-top) for w in weights]
        posterior = tuple(p / sum(masses) for p in masses)
        if posterior[1] >= .5:
            boundaries.add(i)
    return boundaries


def segment_trials():
    threshold, emissions, transitions = fit()
    rows = []
    for seed in range(40, 64):
        for shift in (1.5, 3, 6):
            values, expected = sequence(seed, shift)
            samples = [EventSample(str(i), AT + timedelta(seconds=i), x) for i, x in enumerate(values)]

            def bayesian():
                found = episodes(samples, detector=GaussianBOCPD(**PARAMETERS), threshold=.5, model_version="experiment-v1")
                assert sum(len(x.observations) for x in found) == len(values)
                return {int(x.observations[0]) for x in found[1:]}

            approaches = {
                "fixed": lambda: set(range(30, len(values), 30)),
                "feature_threshold": lambda: {i for i, x in enumerate(differences(values), 1) if x >= threshold},
                "gaussian_bocpd": bayesian,
                "gaussian_hmm": lambda: hmm(values, emissions, transitions),
            }
            for name, detect in approaches.items():
                then = perf_counter_ns()
                predicted = detect()
                elapsed = (perf_counter_ns() - then) / 1e6
                f1, wd = score(predicted, expected, len(values))
                rows.append(dict(seed=seed, shift=shift, algorithm=name, f1=f1, window_diff=wd,
                                 ms=elapsed, expected=sorted(expected), predicted=sorted(predicted)))
    summary = {}
    for name in {r["algorithm"] for r in rows}:
        subset = [r for r in rows if r["algorithm"] == name]
        summary[name] = {k: mean(r[k] for r in subset) for k in ("f1", "window_diff")}
        summary[name]["median_ms_per_90_samples"] = median(r["ms"] for r in subset)
    return dict(development_seeds=[0, 23], test_seeds=[40, 63], threshold=threshold, emissions=emissions,
                transitions=transitions, summary=summary, trials=rows)


def retrieval_trials(dense=None):
    provider = HashNgramEmbedding()
    rows = []
    for name, near, exact in [
        ("kitchen", "kitchen tools pans", "pan skillet"),
        ("garden", "garden seeds pot", "potting soil"),
        ("camera", "camera bag", "camera lens"),
        ("coffee", "coffee shop", "hand ground coffee"),
    ]:
        query = f"{name} {exact}"
        valid = TimeInterval(AT, open_end=True)
        candidates = [Candidate("near", "personal", near, valid), Candidate("exact", "personal", exact, valid),
                      Candidate("noise", "personal", "unrelated", valid), Candidate("hidden", "secret", query, valid),
                      Candidate("expired", "personal", query, TimeInterval(AT - timedelta(days=1), AT))]
        lexical, hashed = lexical_channel(query), embedding_channel(query, provider)

        def graph(items):
            pagerank = personalized_pagerank(
                [x.ref for x in items], [("near", "exact"), ("near", "hidden")], {"near": 1.0},
                authorized=lambda _: True, recheck=lambda: True, alpha=.15, tolerance=1e-8,
                max_iterations=128, max_nodes=8, max_edges=8,
            )
            return [ref for ref, score in pagerank.scores if score > 0]

        variants = {"lexical": {"lexical": lexical}, "hash": {"hash": hashed},
                    "hash_hybrid": {"lexical": lexical, "hash": hashed},
                    "hash_hybrid_graph": {"lexical": lexical, "hash": hashed, "graph": graph}}
        if dense is not None:
            embedded = embedding_channel(query, dense)
            variants.update(dense={"dense": embedded},
                            dense_hybrid={"lexical": lexical, "dense": embedded},
                            dense_hybrid_graph={"lexical": lexical, "dense": embedded, "graph": graph},
                            dense_hybrid_graph_advisory={"lexical": lexical, "dense": embedded, "graph": graph})
        for label, channels in variants.items():
            result = [ref for ref, _ in rank_authorized(candidates, channels, authorize=lambda r: r.bank == "personal",
                                                        recheck=lambda: True, at=AT, k=60, limit=3,
                                                        candidate_budget=8, per_channel_budget=8,
                                                        advisory_channels=frozenset({"graph"}) if label.endswith("advisory") else frozenset())]
            assert {"hidden", "expired"}.isdisjoint(result)
            rows.append(dict(query_family=name, approach=label, refs=result,
                             reciprocal_rank=1 / (result.index("exact") + 1) if "exact" in result else 0))
    return rows


if __name__ == "__main__":
    dense = None
    if len(sys.argv) > 2:
        from cognitive_memory.retrieval.local_bge import LocalBgeEmbedding
        dense = LocalBgeEmbedding(Path(sys.argv[2]))
    retrieval = retrieval_trials(dense)
    retrieval_summary = {}
    for name in {row["approach"] for row in retrieval}:
        subset = [row for row in retrieval if row["approach"] == name]
        retrieval_summary[name] = {
            "recall_at_3": mean(bool(row["reciprocal_rank"]) for row in subset),
            "mrr_at_3": mean(row["reciprocal_rank"] for row in subset),
        }
    report = {"experiment_id": "cca2-synthetic-v1", "python": sys.version.split()[0],
              "fixture_digest": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "policy_version": "isolation-only", "bocpd": PARAMETERS, "event": segment_trials(),
              "retrieval": retrieval, "retrieval_summary": retrieval_summary, "embedding": "hash-ngram/1",
              "dense_model": None if dense is None else [dense.model_id, dense.version],
              "approval_status": "isolated research only"}
    Path(sys.argv[1]).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report["event"]["summary"]))
