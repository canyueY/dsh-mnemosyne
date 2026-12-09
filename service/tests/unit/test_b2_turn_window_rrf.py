from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, ObservationIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.retrieval import b2_turn_window as b2, mcre_u2
from cognitive_memory.retrieval.dream_rules import SourceObservation, digest
from cognitive_memory.retrieval.mcre_routes import register
from cognitive_memory.retrieval.mcre_sources import GroundedSource
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database


def sources(*fixtures):
    result = {}
    for oid, session, position, text in fixtures:
        turn = SourceObservation(oid, "personal", session, position, text, "2025-01-01T12:00:00Z",
                                 "user", frozenset({"personal"}))
        result[oid] = GroundedSource(turn, "mem-" + oid, oid, "r-" + oid)
    return result


def pack(items, ranking, *, budget=1000, limit=10, count=len, query="orchids"):
    return b2.pack_turns(
        items, b2.source_order(items), ranking, query=query, as_of="2025-01-02",
        token_budget=budget, session_limit=limit, count_tokens=count,
    )


def ids(projection):
    return [ref[0] for ref in projection["evidence_refs"]]


@pytest.mark.parametrize(("ranking", "expected"), [
    (["a0"], ["a0", "a1"]),
    (["a2"], ["a1", "a2"]),
    (["a0", "a2"], ["a0", "a1", "a2"]),
    (["a0", "a2", "b0"], ["a0", "a1", "a2", "b0", "b1"]),
])
def test_window_boundaries_and_overlap_merge(ranking, expected):
    items = sources(("b0", "b", 0, "bravo"), ("a2", "a", 2, "three"),
                    ("a0", "a", 0, "one"), ("a1", "a", 1, "two"), ("b1", "b", 1, "tail"))
    result = pack(items, ranking)
    assert ids(result) == expected
    assert result["context_tokens"] == len(result["compiled_text"])
    for oid in expected:
        assert result["compiled_text"].count(f" {oid} turn=") == 1


def test_long_center_guard_and_revoked_position_gap():
    items = sources(("a0", "a", 0, "short"), ("a1", "a", 1, "long " * 50),
                    ("a2", "a", 2, "small"), ("a4", "a", 4, "past the gap"))
    assert ids(pack(items, ["a1"], budget=500)) == ["a1"]
    assert ids(pack(items, ["a4"])) == ["a4"]


def test_window_requires_unambiguous_source_positions():
    items = sources(("a0", "a", 0, "unknown"), ("a1", "a", 1, "known"),
                    ("a2", "a", 2, "ambiguous one"), ("a2-copy", "a", 2, "ambiguous two"))
    items["a0"] = replace(items["a0"], has_turn_position=False)
    assert ids(pack(items, ["a0"])) == ["a0"]
    assert ids(pack(items, ["a1"])) == ["a1"]


def test_scope_budget_affects_sessions_only():
    items = sources(("a0", "a", 0, "orchid"), ("a1", "a", 1, "fern"), ("b0", "b", 0, "lily"))
    assert ids(pack(items, ["a0", "b0"], limit=1)) == ["a0", "a1"]
    assert not ids(pack(items, ["a0", "b0"], limit=0))


def test_bm25_and_dense_rrf_have_independent_ranks():
    items = sources(("a", "a", 0, "orchid " * 6), ("b", "b", 0, "orchid fern"),
                    ("c", "c", 0, "calm field"))
    order = b2.source_order(items)
    lexical = b2.bm25_order("orchid", items, order)
    assert lexical == ["a", "b", "c"]
    documents = {"a": [-1, 0], "b": [0, 1], "c": [1, 0]}
    assert b2.fuse_turns(lexical, order, [1, 0], documents) == ["a", "c", "b"]
    assert b2.bm25_order("orchid", {}, []) == []
    assert b2.fuse_turns([], [], [], {}) == []


def test_raw_anchor_and_exact_final_recount_trims_source_tail():
    original = "  e\u0301 与 🌱\r\n原文\t尾空格  "
    items = sources(("a0", "a", 0, original), ("a1", "a", 1, "tail-marker"))

    def nonadditive(text):
        return len(text) + (4000 if "tail-marker" in text and "\nQuestion:" in text else 0)

    result = pack(items, ["a0"], count=nonadditive)
    assert ids(result) == ["a0"]
    assert result["compiled_text"].endswith(original)
    assert result["evidence_refs"] == [["a0", 0, 0, len(original)]]
    assert result["dropped_refs"] == [["a1", 1, 0, len("tail-marker")]]
    assert result["reader_prompt_tokens"] <= 4096
    assert result["reader_prompt"]["user"].endswith(result["compiled_text"])


def test_empty_and_envelope_budget():
    result = pack({}, [])
    assert result["compiled_text"] == "" and result["context_tokens"] == 0
    assert result["evidence_refs"] == [] and result["reader_prompt_tokens"] <= 4096
    with pytest.raises(b2.ReaderBudgetExceeded):
        pack({}, [], query="x" * 4096)


@pytest.fixture
def scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("MNEMOSYNE_MCRE_BGE_DIR", str(tmp_path))
    monkeypatch.setenv("MNEMOSYNE_MCRE_TOKENIZER", str(tmp_path / "tokenizer.json"))
    monkeypatch.delenv("MNEMOSYNE_MCRE_RETRIEVAL_MODE", raising=False)
    monkeypatch.delenv("MNEMOSYNE_MCRE_BGE_MODEL", raising=False)
    # The HTTP contract uses a deterministic local tokenizer for these budget fixtures.
    monkeypatch.setattr(mcre_u2, "tokenizer_file",
                        lambda _: SimpleNamespace(encode=lambda value, **_: SimpleNamespace(ids=value)))
    with closing(Database(tmp_path / "bank.sqlite3")) as db:
        db.ensure_schema()
        ensure_default_banks(db)
        service = MemoryService(db, EventBus())
        store = ScenarioStore(db)
        agent = "agent:b2-test"
        register_agent(db, agent_id=agent)
        grant = issue_grant(db, agent, permissions=["memory.read"], banks=["personal"])
        scope = store.create_scenario(name="orchid", owner=agent, status="active")["scenario"]["id"]
        task = store.create_task_context(principal=agent, scenario_id=scope, allowed_banks=["personal"])["task_context"]["id"]
        app = FastAPI()
        register(app, service, "/api/v1")
        with TestClient(app) as client:
            yield SimpleNamespace(db=db, client=client, agent=agent, service=service, store=store, scope=scope,
                                  headers={"X-Agent-Id": agent, "X-Agent-Token": grant["agent_token"]},
                                  body={"query": "orchids", "bank_id": "personal", "task_context_id": task})


def add_turn(fixture, index, text, *, visible=True, speaker=None):
    obs = fixture.service.capture_observation(ObservationIn(
        source_kind="dialog", content=text, occurred_at="2025-01-01T12:00:00Z",
        metadata={"session_id": "garden", "turn_index": index, "role": "user", "speaker": speaker},
    ))
    memory = fixture.service.propose_memory(MemoryProposeIn(
        type="working", status="active", content=text, source_ids=[obs.id],
    ))
    if visible:
        fixture.store.add_membership(fixture.scope, memory.id, object_kind="Memory", status="confirmed")
    return obs


def request(fixture, **body):
    return fixture.client.post("/api/v1/retrieve/mcre", headers=fixture.headers, json=fixture.body | body)


def test_default_and_b2_http_anchors_and_scope(scoped, monkeypatch):
    visible = add_turn(scoped, 0, "I counted three orchids.\nYesterday we planted more.", speaker="Gardener")
    secret = add_turn(scoped, 1, "restricted neighbor", visible=False)
    assert secret.content == "restricted neighbor"
    encoded = []

    def encode(model_dir, texts):
        encoded.extend(texts)
        return [[1, 0] for _ in texts]

    monkeypatch.setattr(mcre_u2, "embed", encode)
    legacy = request(scoped)
    assert legacy.status_code == 200, legacy.text
    assert "reader_prompt" not in legacy.json()
    assert legacy.json()["channel_counts"]["turn"] == 1
    monkeypatch.setenv("MNEMOSYNE_MCRE_RETRIEVAL_MODE", "b2")
    response = request(scoped)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["retrieval_mode"] == "b2"
    assert body["compiled_text"].endswith(visible.content)
    assert body["source_anchors"] == [{
        "observation_id": visible.id, "session_id": "garden", "turn_index": 0,
        "char_start": 0, "char_end": len(visible.content), "quote_sha256": digest(visible.content),
        "recorded_at": visible.occurred_at, "speaker": "Gardener",
    }]
    assert body["channel_counts"] == {"dense": 1, "bm25": 1}
    assert secret.content not in response.text and secret.content not in encoded
    assert request(scoped, bank_id="team").status_code == 403
    assert request(scoped, query="x" * 4096).status_code == 422


def test_b2_chinese_routes_to_local_provider(scoped, monkeypatch):
    visible = add_turn(scoped, 0, "青桥与白鹭")
    calls = []

    class ChineseProvider:
        version = "fixture-zh"

        def __init__(self, directory):
            assert isinstance(directory, Path)

        def embed_query(self, text):
            calls.append(("query", text))
            return [1, 0]

        def embed_document(self, text):
            calls.append(("document", text))
            return [1, 0]

    monkeypatch.setattr(mcre_u2, "LocalBgeEmbedding", ChineseProvider)
    monkeypatch.setenv("MNEMOSYNE_MCRE_RETRIEVAL_MODE", "b2")
    monkeypatch.setenv("MNEMOSYNE_MCRE_BGE_MODEL", "bge-small-zh-v1.5")
    response = request(scoped, query="青桥")
    assert response.status_code == 200, response.text
    assert response.json()["embedding_model"] == "BAAI/bge-small-zh-v1.5"
    assert response.json()["embedding_revision"] == "fixture-zh"
    assert calls == [("query", "青桥"), ("document", visible.content)]


def test_b2_rechecks_grant_after_ranking(scoped, monkeypatch):
    add_turn(scoped, 0, "secret orchids")
    monkeypatch.setenv("MNEMOSYNE_MCRE_RETRIEVAL_MODE", "b2")

    def encode(model_dir, texts):
        if texts[0].startswith(mcre_u2._QUERY_PREFIX):
            assert revoke_grant(scoped.db, scoped.agent, reason="test")["ok"]
        return [[1, 0] for _ in texts]

    monkeypatch.setattr(mcre_u2, "embed", encode)
    response = request(scoped)
    assert response.status_code == 403 and "secret orchids" not in response.text


def test_empty_scope_does_not_load_embeddings(scoped, monkeypatch):
    monkeypatch.setenv("MNEMOSYNE_MCRE_RETRIEVAL_MODE", "b2")

    def forbidden(*args):
        pytest.fail("empty bank must not invoke the embedding provider")

    monkeypatch.setattr(mcre_u2, "embed", forbidden)
    response = request(scoped)
    assert response.status_code == 200, response.text
    assert response.json()["evidence_refs"] == []
