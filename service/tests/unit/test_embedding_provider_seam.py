# -*- coding: utf-8 -*-
"""F1：EmbeddingProvider 注入口、降级回执与离线消融保证。"""
from __future__ import annotations

import io
import json
import os
import unittest
from unittest import mock

from cognitive_memory.retrieval import embedding_adapter as adapter
from cognitive_memory.retrieval.embedding_adapter import (
    OpenAICompatibleEmbedding,
    ProviderUnavailable,
    clear_providers,
    register_provider,
    resolve_embedding_provider,
)
from cognitive_memory.retrieval.fusion import ablation_report, fuse_channels
from cognitive_memory.retrieval.semantic_sidepath import assist_rerank

_ENV_KEYS = (
    adapter.ENV_ENDPOINT,
    adapter.ENV_MODEL,
    adapter.ENV_API_KEY,
    adapter.ENV_DIMS,
    adapter.ENV_TIMEOUT_MS,
    adapter.ENV_NAME,
)


class KeywordProvider:
    """测试夹具：关键词维度向量，不是语义模型。"""

    model = "fake-keyword"
    dims = 3
    timeout_ms = 100

    def embed(self, text: str) -> list[float]:
        t = str(text)
        return [
            1.0 if ("咖啡" in t or "coffee" in t.lower()) else 0.0,
            1.0 if ("西红柿" in t or "番茄" in t) else 0.0,
            1.0 if ("单车" in t or "自行车" in t) else 0.0,
        ]


class FailingProvider:
    model = "fake-failing"

    def __init__(self, fail_after: int = 0) -> None:
        self.calls = 0
        self.fail_after = fail_after

    def embed(self, text: str) -> list[float]:
        self.calls += 1
        if self.calls > self.fail_after:
            raise RuntimeError("provider_boom")
        return [1.0, 0.0]


class DimShiftProvider:
    model = "fake-dimshift"

    def __init__(self) -> None:
        self.calls = 0

    def embed(self, text: str) -> list[float]:
        self.calls += 1
        return [1.0, 0.0] if self.calls == 1 else [1.0, 0.0, 0.0]


def _candidates() -> list[dict]:
    return [
        {"id": "tomato", "content": "番茄炒蛋的做法", "bank_id": "personal", "metadata": {}},
        {"id": "coffee", "content": "主人喜欢咖啡", "bank_id": "personal", "metadata": {}},
        {"id": "bike", "content": "周末骑自行车", "bank_id": "personal", "metadata": {}},
    ]


class EmbeddingSeamTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_providers()
        self._saved_env = {k: os.environ.get(k) for k in _ENV_KEYS}
        for k in _ENV_KEYS:
            os.environ.pop(k, None)

    def tearDown(self) -> None:
        clear_providers()
        for k, v in self._saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_default_hash_labels_unchanged(self) -> None:
        out = fuse_channels(
            query="喜欢夜航星",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="hash",
            limit=3,
        )
        self.assertEqual(out["embedding_meta"]["embedding_kind"], "hash")
        self.assertTrue(out["embedding_meta"]["do_not_overclaim"])
        self.assertEqual(out["semantic_model"], "unavailable")
        self.assertEqual(out["status"], "ok")
        self.assertNotIn("embedding_provider_degraded", out["reason_codes"])

    def test_registered_provider_upgrades_default_channel(self) -> None:
        register_provider("keyword", KeywordProvider())
        out = fuse_channels(
            query="爱吃西红柿的人",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="hash",
            limit=3,
        )
        self.assertEqual(out["embedding_meta"]["embedding_kind"], "provider")
        self.assertEqual(out["embedding_meta"]["provider"], "keyword")
        self.assertEqual(out["embedding_meta"]["model"], "fake-keyword")
        self.assertEqual(out["semantic_model"], "keyword")
        vec = [c for c in out["channels"] if c["name"] == "vector"][0]
        self.assertEqual(vec["embedding_kind"], "provider")
        self.assertEqual(out["items"][0]["id"], "tomato")
        named = fuse_channels(
            query="爱吃西红柿的人",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="keyword",
            limit=3,
        )
        self.assertEqual(named["items"][0]["id"], "tomato")

    def test_force_hash_and_ablation_stay_offline(self) -> None:
        register_provider("keyword", KeywordProvider())
        out = fuse_channels(
            query="番茄",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="force_hash",
            limit=3,
        )
        self.assertEqual(out["embedding_meta"]["embedding_kind"], "hash")
        abl = ablation_report(query="番茄", candidates=_candidates(), allowed_banks={"personal"}, limit=3)
        self.assertTrue(abl["offline_only"])
        self.assertEqual(abl["metrics"]["cost"]["external_model_calls"], 0)
        self.assertEqual(abl["metrics"]["cost"]["embedding_kind"], "hash")

    def test_provider_failure_degrades_whole_channel(self) -> None:
        register_provider("failing", FailingProvider(fail_after=1))
        out = fuse_channels(
            query="番茄",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="hash",
            limit=3,
        )
        self.assertEqual(out["status"], "partial")
        self.assertIn("embedding_provider_degraded", out["reason_codes"])
        self.assertEqual(out["embedding_meta"]["embedding_kind"], "hash")
        self.assertEqual(out["embedding_meta"]["status"], "degraded")
        self.assertEqual(out["embedding_meta"]["requested_provider"], "failing")
        self.assertEqual(out["semantic_model"], "unavailable")
        self.assertEqual(len(out["items"]), 3)
        self.assertTrue(out["notes"]["hash_not_hq_embedding"])

    def test_dims_mismatch_degrades(self) -> None:
        register_provider("dimshift", DimShiftProvider())
        out = fuse_channels(
            query="番茄",
            candidates=_candidates(),
            allowed_banks={"personal"},
            limit=3,
        )
        self.assertIn("embedding_provider_degraded", out["reason_codes"])
        self.assertIn("embedding_dims_mismatch", out["embedding_meta"]["reason_codes"])

    def test_unregistered_name_falls_back_hash_with_reason(self) -> None:
        out = fuse_channels(
            query="番茄",
            candidates=_candidates(),
            allowed_banks={"personal"},
            embedding_provider="not_registered",
            limit=3,
        )
        self.assertEqual(out["embedding_meta"]["embedding_kind"], "hash")
        self.assertIn("provider_not_registered", out["embedding_meta"]["reason_codes"])

    def test_receipts_never_carry_secrets(self) -> None:
        secret = "sk-test-SECRET-123"
        with mock.patch.dict(
            os.environ,
            {
                adapter.ENV_ENDPOINT: f"https://embed.example/v1/embeddings?token={secret}",
                adapter.ENV_MODEL: "test-model",
                adapter.ENV_API_KEY: secret,
            },
        ):
            provider, receipt = resolve_embedding_provider("hash")
        self.assertIsNotNone(provider)
        blob = json.dumps(receipt, ensure_ascii=False)
        self.assertNotIn(secret, blob)
        self.assertNotIn("embed.example", blob)
        self.assertEqual(receipt["kind"], "external")
        self.assertEqual(receipt["model"], "test-model")

    def test_assist_uses_provider_and_degrades(self) -> None:
        register_provider("keyword", KeywordProvider())
        items = [{"id": "t", "content": "番茄炒蛋", "score": {"total": 0.4}}]
        out = assist_rerank("爱吃西红柿的人", items, weight=0.25)
        self.assertEqual(out["embedding"]["provider"], "keyword")
        self.assertFalse(out["authoritative"])
        self.assertTrue(out["items"][0]["semantic_assist"])
        self.assertGreater(out["items"][0]["score"]["semantic"], 0.9)
        clear_providers()
        register_provider("failing", FailingProvider())
        degraded = assist_rerank("爱吃西红柿的人", items, weight=0.25)
        self.assertEqual(degraded["embedding"]["status"], "degraded")
        self.assertTrue(degraded["assistive_only"])
        self.assertEqual(len(degraded["items"]), 1)

    def test_blend_weight_cap_preserved(self) -> None:
        register_provider("keyword", KeywordProvider())
        items = [{"id": "t", "content": "番茄炒蛋", "score": {"total": 0.4}}]
        out = assist_rerank("爱吃西红柿的人", items, weight=5.0)
        self.assertLessEqual(out["items"][0]["score"]["total"], 0.4 * 0.4 + 0.6 + 1e-9)


class _FakeResponse:
    def __init__(self, body: dict) -> None:
        self._buf = io.BytesIO(json.dumps(body).encode("utf-8"))

    def read(self) -> bytes:
        return self._buf.read()

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args) -> bool:
        return False


class HttpAdapterTests(unittest.TestCase):
    def test_request_shape_and_timeout(self) -> None:
        seen: dict = {}

        def transport(req, timeout=None):
            seen["url"] = req.full_url
            seen["headers"] = dict(req.header_items())
            seen["payload"] = json.loads(req.data.decode("utf-8"))
            seen["timeout"] = timeout
            return _FakeResponse({"data": [{"embedding": [0.1, 0.2, 0.3]}]})

        provider = OpenAICompatibleEmbedding(
            endpoint="https://embed.example/v1/embeddings",
            model="m1",
            api_key="sk-key",
            dims=3,
            timeout_ms=2500,
            transport=transport,
        )
        vec = provider.embed("番茄")
        self.assertEqual(vec, [0.1, 0.2, 0.3])
        self.assertEqual(seen["payload"], {"model": "m1", "input": "番茄", "dimensions": 3})
        self.assertEqual(seen["timeout"], 2.5)
        auth = {k.lower(): v for k, v in seen["headers"].items()}.get("authorization")
        self.assertEqual(auth, "Bearer sk-key")

    def test_bad_responses_raise_provider_unavailable(self) -> None:
        for body in ({}, {"data": []}, {"data": [{"embedding": []}]}, {"data": [{"embedding": [1.0]}]}):
            provider = OpenAICompatibleEmbedding(
                endpoint="https://embed.example",
                model="m1",
                dims=3,
                transport=lambda req, timeout=None: _FakeResponse(body),
            )
            with self.assertRaises(ProviderUnavailable):
                provider.embed("x")

    def test_transport_error_degrades_not_crashes(self) -> None:
        def broken(req, timeout=None):
            raise OSError("network_down")

        provider = OpenAICompatibleEmbedding(
            endpoint="https://embed.example", model="m1", transport=broken
        )
        with self.assertRaises(ProviderUnavailable):
            provider.embed("x")
        register_provider("http_broken", provider)
        try:
            out = fuse_channels(
                query="番茄",
                candidates=_candidates(),
                allowed_banks={"personal"},
                limit=3,
            )
            self.assertIn("embedding_provider_degraded", out["reason_codes"])
            self.assertEqual(len(out["items"]), 3)
        finally:
            clear_providers()


if __name__ == "__main__":
    unittest.main()