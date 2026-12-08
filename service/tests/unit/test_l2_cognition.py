from types import SimpleNamespace

from cognitive_memory.cognition.emotion_decoder import decode_emotion_message
from cognitive_memory.cognition.selective_replay import (
    ReplayDraft,
    ReplayJob,
    ReplayPolicy,
    ReplayTag,
    replay,
)
from cognitive_memory.cognition.tip_of_tongue_recall import CueInvertedIndex, recall


def test_indexed_recognition_breaks_a_cue_tie_by_recency(tmp_path):
    sources = {
        "a-old": ("A prior observation", {"n3_clues": {"scene": "studio", "entities": ["Alice"],
                                                       "event_at": "2025-01-01T00:00:00Z"}}),
        "z-new": ("A newer observation", {"n3_clues": {"scene": "studio", "entities": ["Alice"],
                                                       "event_at": "2025-01-02T00:00:00Z"}}),
    }
    clues = SimpleNamespace(time_start=None, scene="studio", encoding_context=None, entities=["Alice"], roles=[])
    index = CueInvertedIndex(str(tmp_path / "cues.sqlite3"))
    try:
        assert index.index_sources(sources) == 4
        result = recall(sources, query="missing", clues=clues, limit=1, cue_index=index)
        assert result["route"] == "recognition"
        assert result["cards"][0]["source_ref"] == "z-new"
        # A stale indexed entry cannot return a source absent from the authorized view.
        filtered = recall({"a-old": sources["a-old"]}, query="missing", clues=clues, limit=1, cue_index=index)
        assert [card["source_ref"] for card in filtered["cards"]] == ["a-old"]
    finally:
        index.close()


def test_tag_bucketed_replay_admits_a_tail_conflict_under_the_scan_cap():
    jobs = [ReplayJob("first", 1, "group", frozenset({ReplayTag.OUTCOME})),
            ReplayJob("tail", 1, "group", frozenset({ReplayTag.CONFLICT}))]
    policy = ReplayPolicy("l2", {ReplayTag.OUTCOME: 1, ReplayTag.CONFLICT: 4},
                          waiting_weight=0, repeat_penalty=0, fair=False, budget=2,
                          max_jobs=1, max_scan=1, max_attempts=2, failure_limit=2, timeout=1)
    callbacks = {"visible": lambda job: True, "lease_current": lambda: True,
                 "executor": lambda job: ReplayDraft(job.ref, "test")}
    legacy = replay(jobs, policy, **callbacks)
    assert legacy.stop_reason == "scan_budget"
    assert not legacy.drafts
    assert [d.source for d in replay(jobs, policy, tag_bucketed=True, **callbacks).drafts] == ["tail"]


def test_emotion_classifier_is_allowlisted_and_runs_only_in_pcd():
    calls = []

    def classify(text):
        calls.append(text)
        return {"anger": 2, "clinical_depression": 0.9}

    pcd = decode_emotion_message("another alert", domain="PCD", semantic_classifier=classify)
    wcd = decode_emotion_message("another alert", domain="WCD", semantic_classifier=classify)
    assert calls == ["another alert"]
    assert len(pcd["emotion_dimensions"]) == 1
    assert pcd["emotion_dimensions"][0]["intensity_1_100"] == 95.0
    assert not pcd["clinical_diagnosis_emitted"]
    assert not wcd["wcd_safety_gate_relaxed"]
