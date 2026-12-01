from dataclasses import replace
from datetime import datetime, timedelta, timezone
from math import isclose

import pytest

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.events.episodes import EventSample, episodes
from cognitive_memory.events.segmentation import GaussianBOCPD
from cognitive_memory.retrieval.authorized_graph import personalized_pagerank
from cognitive_memory.retrieval.cca_hybrid import Candidate, embedding_channel, lexical_channel, rank_authorized
from cognitive_memory.retrieval.pattern_candidates import Pattern, classify_pattern
from cognitive_memory.retrieval.semantic import HashNgramEmbedding
from cognitive_memory.strategy.procedure import Procedure, ProcedureKey, Step


AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def detector(max_run=64):
    return GaussianBOCPD(hazard=.05, prior_mean=0, prior_variance=4,
                         noise_variance=.25, max_run=max_run)


def test_bocpd_two_step_matches_normal_mixture():
    from math import exp, pi, sqrt
    model = detector()
    model.update("a", 0)
    got = model.update("b", 1)
    reset = .05 * exp(-.5 / 4.25) / sqrt(2 * pi * 4.25)
    variance = .25 + 1 / (1 / 4 + 1 / .25)
    growth = .95 * exp(-.5 / variance) / sqrt(2 * pi * variance)
    assert got.probability == pytest.approx(reset / (reset + growth))


def test_episode_shift_preserves_sources_and_model():
    samples = [EventSample(str(i), AT + timedelta(seconds=i), value)
               for i, value in enumerate([0.] * 23 + [5.] * 19)]
    result = episodes(samples, detector=detector(), threshold=.5, model_version="gaussian-v1",
                      parent_id="parent")
    assert [len(e.observations) for e in result] == [23, 19]
    assert all(e.parent_id == "parent" and e.model_version == "gaussian-v1" for e in result)
    assert [r for e in result for r in e.observations] == [s.ref for s in samples]
    fixed = episodes(samples, fixed_window=20, model_version="fixed-v1")
    assert [len(e.observations) for e in fixed] == [20, 20, 2]
    with pytest.raises(ValueError, match="ordered"):
        episodes(list(reversed(samples)), fixed_window=20, model_version="fixed-v1")


def test_pruned_posterior_is_bounded_and_normalized():
    model = detector(5)
    estimates = [model.update(str(i), .1) for i in range(25)]
    assert any(e.dropped_mass > 0 for e in estimates)
    assert max(r for r, p in model.posterior) == 5
    assert isclose(sum(p for r, p in model.posterior), 1)
    assert all(0 <= e.probability <= 1 for e in estimates)


def test_pattern_similarity_never_merges_homonyms_or_history():
    x = Pattern("a", "personal", "entity-a", "event-a", "likes", "tea", True, AT, "project")
    def check(y, **options):
        return classify_pattern(x, y, authorized=lambda _: True, recheck=lambda: True,
                                similar=True, **options)
    assert check(replace(x, ref="b", entity="entity-b")).relation == "similar"
    assert check(replace(x, ref="b", valid_at=AT + timedelta(days=1))).relation == "same_event"
    assert check(replace(x, ref="b", polarity=False)).relation == "contradicts"
    assert check(replace(x, ref="b", valid_at=AT - timedelta(days=1), value="water"),
                 explicit_supersedes=True).relation == "supersedes"
    assert check(replace(x, ref="b", valid_at=None)).epistemic == "hypothesis"
    assert classify_pattern(x, x, authorized=lambda _: True, recheck=lambda: False, similar=True) is None


def test_hybrid_filters_before_embedding_and_after_channel_output():
    live = TimeInterval(AT, open_end=True)
    rows = (Candidate("a", "personal", "kitchen pan", live),
            Candidate("b", "secret", "kitchen secret", live),
            Candidate("c", "personal", "kitchen pan", TimeInterval(AT - timedelta(days=1), AT)),
            Candidate("d", "personal", "garden", live))

    class Recorder(HashNgramEmbedding):
        def embed_document(self, text):
            assert text in {"kitchen pan", "garden"}
            return super().embed_document(text)

    channels = {"lexical": lexical_channel("kitchen pan"), "embedding": embedding_channel("kitchen pan", Recorder()),
                "foreign": lambda _: ["secret-id", "b", "c", "a", "a"]}
    args = dict(authorize=lambda row: row.bank == "personal", at=AT, k=60,
                limit=2, candidate_budget=8, per_channel_budget=6)
    result = rank_authorized(rows, channels, recheck=lambda: True, **args)
    assert [ref for ref, _ in result] == ["a"]
    assert result[0][1] == pytest.approx(3 / 61)
    assert rank_authorized(rows, channels, recheck=lambda: False, **args) is None


def test_private_edge_cannot_change_ppr_or_receive_dangling_mass():
    args = dict(seeds={"a": 1, "secret": 100}, authorized=lambda x: x != "secret",
                alpha=.15, tolerance=1e-10, max_iterations=200, max_nodes=3, max_edges=3)
    pure = personalized_pagerank(["a", "b"], [("a", "b")], recheck=lambda: True, **args)
    hidden = personalized_pagerank(["a", "b", "secret"], [("a", "b"), ("a", "secret"), ("secret", "b")],
                                   recheck=lambda: True, **args)
    assert hidden == pure and pure.converged
    assert sum(score for _, score in pure.scores) == pytest.approx(1)
    assert personalized_pagerank(["a"], [], recheck=lambda: False, **args) is None


def test_versioned_procedure_checks_scope_revision_conditions_and_acyclicity():
    key = ProcedureKey("reader", "personal", 1, "m1", "p1", "template", "1", ("task",))
    draft = Procedure(key, (Step("pack", ("read",)), Step("read", conditions=("authorized",))), AT + timedelta(days=1))
    assert draft.plan(key, AT, frozenset({"authorized"}), lambda: True) == ("read", "pack")
    assert draft.plan(replace(key, grant_revision=2), AT, frozenset({"authorized"}), lambda: True) is None
    assert draft.plan(key, AT, frozenset(), lambda: True) is None
    assert draft.plan(key, AT, frozenset({"authorized"}), lambda: False) is None
    with pytest.raises(ValueError, match="cycle"):
        replace(draft, steps=(Step("a", ("b",)), Step("b", ("a",)))).plan(key, AT, frozenset(), lambda: True)
