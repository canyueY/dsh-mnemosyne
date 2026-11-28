"""T2 contract tests. Providers below are deterministic test fixtures."""

from unittest.mock import patch

import pytest

from cognitive_memory.retrieval import embedding_adapter as adapter
from cognitive_memory.retrieval.fusion import fuse_channels
from cognitive_memory.retrieval.semantic import (
    EmbeddingSpace,
    HashNgramEmbedding,
    ProviderUnavailable,
    hashed_embedding,
)
from cognitive_memory.retrieval.semantic_sidepath import assist_rerank


class FixtureProvider:
    dim = 2
    model_id = "fixture-model"
    version = "revision-1"

    def __init__(self):
        self.calls = []

    def embed_query(self, text):
        self.calls.append(("query", text))
        return [1.0, 0.0]

    def embed_document(self, text):
        self.calls.append(("document", text))
        return [1.0, 0.0]


def test_hash_provider_preserves_exact_vectors():
    provider = HashNgramEmbedding()
    for text in ("番茄炒蛋", "Windows 11", ""):
        assert provider.embed_query(text) == provider.embed_document(text) == hashed_embedding(text)
    assert (provider.model_id, provider.version, provider.dim) == ("hash-ngram", "1", 512)


def test_fusion_and_assist_each_use_distinct_input_roles():
    provider = FixtureProvider()
    docs = [{"id": "x", "content": "a", "score": {"total": 0.4}, "confidence": 0.2}]
    with patch.dict(adapter._REGISTRY, {"fixture": provider}, clear=True):
        fused = fuse_channels(query="q", candidates=docs, embedding_provider="fixture")
        assisted = assist_rerank("q", docs)
    assert provider.calls == [("query", "q"), ("document", "a")] * 2
    assert fused["embedding_meta"]["model_id"] == provider.model_id
    assert fused["embedding_meta"]["version"] == provider.version
    assert assisted["embedding"]["version"] == provider.version
    assert assisted["items"][0]["confidence"] == 0.2
    assert assisted["items"][0]["authoritative"] is False


def test_same_dimension_different_model_version_is_rejected():
    provider = FixtureProvider()
    query = EmbeddingSpace(provider).query("q")
    provider.version = "revision-2"
    document = EmbeddingSpace(provider).document("a")
    with pytest.raises(ProviderUnavailable, match="embedding_identity_mismatch"):
        query.similarity(document)


def test_provider_version_change_restarts_channel_on_hash():
    class RotatingProvider(FixtureProvider):
        def embed_document(self, text):
            self.version = "revision-2"
            return [1.0, 0.0]

    docs = [{"id": "x", "content": "a", "score": {"total": 0.4}}]
    with patch.dict(adapter._REGISTRY, {"fixture": RotatingProvider()}, clear=True):
        fused = fuse_channels(query="q", candidates=docs)
    with patch.dict(adapter._REGISTRY, {"fixture": RotatingProvider()}, clear=True):
        assisted = assist_rerank("q", docs)
    assert fused["embedding_meta"]["embedding_kind"] == "hash"
    assert fused["embedding_meta"]["reason_codes"] == ["embedding_identity_mismatch"]
    assert assisted["embedding"]["kind"] == "hash"
    assert assisted["embedding"]["reason_codes"] == ["embedding_identity_mismatch"]


def test_explicit_hash_ngram_bypasses_registered_provider():
    provider = FixtureProvider()
    with patch.dict(adapter._REGISTRY, {"fixture": provider}, clear=True):
        with patch.dict("os.environ", {adapter.ENV_NAME: "hash-ngram"}):
            fused = fuse_channels(query="q", candidates=[{"id": "x", "content": "a"}])
            assisted = assist_rerank("q", [{"id": "x", "content": "a"}])
    assert provider.calls == []
    assert fused["embedding_meta"]["embedding_kind"] == "hash"
    assert assisted["embedding"]["kind"] == "hash"


def test_nonfinite_vector_and_provider_error_do_not_escape_to_trace():
    class BrokenProvider(FixtureProvider):
        def embed_query(self, text):
            if text == "private":
                raise RuntimeError("private endpoint and token")
            return [float("nan"), 0.0]

    with patch.dict(adapter._REGISTRY, {"fixture": BrokenProvider()}, clear=True):
        for query, reason in (("private", "embedding_provider_error"), ("numeric", "embedding_nonfinite_vector")):
            fused = fuse_channels(query=query, candidates=[{"id": "x", "content": "a"}])
            assert fused["embedding_meta"]["reason_codes"] == [reason]
