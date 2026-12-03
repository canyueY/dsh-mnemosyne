# -*- coding: utf-8 -*-
"""Embedding provider 注入口（F1）。

- 宿主可用 register_provider() 注入实现 EmbeddingProvider 的对象，
  或用 DSH_MEMORY_EMBEDDING_* 环境变量配置 OpenAI 兼容 HTTP 端点。
- 未配置/不可用时回退离线哈希向量，回执标 degraded/unavailable，不冒充语义模型。
- 回执只含 provider/model/dims/timeout/status/reason，绝不携带密钥或完整 URL。
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from cognitive_memory.retrieval.local_bge import BGE_NAME, LocalBgeEmbedding
from cognitive_memory.retrieval.semantic import (
    EmbeddingProvider,
    LegacyEmbeddingProvider,
    ProviderUnavailable,
)

ENV_ENDPOINT = "DSH_MEMORY_EMBEDDING_ENDPOINT"
ENV_MODEL = "DSH_MEMORY_EMBEDDING_MODEL"
ENV_VERSION = "DSH_MEMORY_EMBEDDING_VERSION"
ENV_API_KEY = "DSH_MEMORY_EMBEDDING_API_KEY"
ENV_DIMS = "DSH_MEMORY_EMBEDDING_DIMS"
ENV_TIMEOUT_MS = "DSH_MEMORY_EMBEDDING_TIMEOUT_MS"
ENV_NAME = "DSH_MEMORY_EMBEDDING_PROVIDER"
ENV_LOCAL_DIR = "DSH_MEMORY_EMBEDDING_LOCAL_DIR"

DEFAULT_TIMEOUT_MS = 5000

_HASH_NAMES = {None, "", "hash", "hashed", "offline_hash"}
_FORCE_HASH = "force_hash"

RegisteredProvider = EmbeddingProvider | LegacyEmbeddingProvider
_REGISTRY: dict[str, RegisteredProvider] = {}


def register_provider(name: str, provider: RegisteredProvider) -> None:
    _REGISTRY[str(name)] = provider


def unregister_provider(name: str) -> None:
    _REGISTRY.pop(str(name), None)


def clear_providers() -> None:
    _REGISTRY.clear()


def _hash_receipt(*, status: str = "unavailable", reason: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {
        "provider": None,
        "kind": "hash",
        "status": status,
        "reason_codes": [reason] if reason else [],
    }
    return out


class OpenAICompatibleEmbedding:
    """OpenAI 兼容 /embeddings 端点；transport 可注入以便离线测试。"""

    def __init__(
        self,
        *,
        endpoint: str,
        model: str,
        version: str = "unversioned",
        api_key: str = "",
        dims: int | None = None,
        timeout_ms: int = DEFAULT_TIMEOUT_MS,
        transport: Callable[..., Any] | None = None,
    ) -> None:
        self._endpoint = str(endpoint)
        self._model = str(model)
        self._version = str(version or "unversioned")
        self._api_key = str(api_key or "")
        self._dims = int(dims) if dims else None
        self._timeout_ms = max(1, int(timeout_ms))
        self._transport = transport or urllib.request.urlopen

    @property
    def model(self) -> str:
        return self._model

    @property
    def model_id(self) -> str:
        return self._model

    @property
    def version(self) -> str:
        return self._version

    @property
    def dim(self) -> int | None:
        return self._dims

    @property
    def dims(self) -> int | None:
        return self._dims

    @property
    def timeout_ms(self) -> int:
        return self._timeout_ms

    def embed_query(self, text: str) -> list[float]:
        return self.embed(text)

    def embed_document(self, text: str) -> list[float]:
        return self.embed(text)

    def embed(self, text: str) -> list[float]:
        payload: dict[str, Any] = {"model": self._model, "input": str(text)}
        if self._dims:
            payload["dimensions"] = self._dims
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        req = urllib.request.Request(
            self._endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with self._transport(req, timeout=self._timeout_ms / 1000.0) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except ProviderUnavailable:
            raise
        except Exception as exc:
            raise ProviderUnavailable(f"embedding_request_failed:{type(exc).__name__}") from exc
        rows = body.get("data") if isinstance(body, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ProviderUnavailable("embedding_bad_response")
        vec = rows[0].get("embedding") if isinstance(rows[0], dict) else None
        if not isinstance(vec, list) or not vec:
            raise ProviderUnavailable("embedding_bad_vector")
        out = [float(x) for x in vec]
        if self._dims and len(out) != self._dims:
            raise ProviderUnavailable("embedding_dims_mismatch")
        return out


def _env_provider() -> OpenAICompatibleEmbedding | None:
    endpoint = str(os.environ.get(ENV_ENDPOINT) or "").strip()
    model = str(os.environ.get(ENV_MODEL) or "").strip()
    if not endpoint or not model:
        return None
    dims_raw = str(os.environ.get(ENV_DIMS) or "").strip()
    timeout_raw = str(os.environ.get(ENV_TIMEOUT_MS) or "").strip()
    return OpenAICompatibleEmbedding(
        endpoint=endpoint,
        model=model,
        version=str(os.environ.get(ENV_VERSION) or "").strip(),
        api_key=str(os.environ.get(ENV_API_KEY) or ""),
        dims=int(dims_raw) if dims_raw.isdigit() else None,
        timeout_ms=int(timeout_raw) if timeout_raw.isdigit() else DEFAULT_TIMEOUT_MS,
    )


def resolve_embedding_provider(requested: str | None) -> tuple[RegisteredProvider | None, dict[str, Any]]:
    """返回 (provider, 回执)。provider=None 表示走离线哈希。

    - hash-ngram/force_hash：强制离线，忽略注册表与外部端点配置。
    - None/"hash"/"hashed"/"offline_hash"：缺省；已注册或已配置则升级，否则哈希。
    - 其他名称：按注册表查找；未注册 → 哈希 + provider_not_registered。
    """
    name = str(requested).strip() if requested is not None else None
    if name in {_FORCE_HASH, "hash-ngram"}:
        return None, _hash_receipt(reason="force_hash")
    preferred = str(os.environ.get(ENV_NAME) or "").strip() if name in _HASH_NAMES else name
    if preferred == BGE_NAME:
        directory = str(os.environ.get(ENV_LOCAL_DIR) or "").strip()
        if not directory:
            return None, degraded_receipt({"provider": BGE_NAME}, "embedding_local_assets_missing")
        provider = LocalBgeEmbedding(Path(directory))
        return provider, _provider_receipt(BGE_NAME, provider, status="ok")
    if name in _HASH_NAMES:
        if preferred in {_FORCE_HASH, "hash-ngram"}:
            return None, _hash_receipt(reason="force_hash")
        if preferred and preferred in _REGISTRY:
            return _REGISTRY[preferred], _provider_receipt(preferred, _REGISTRY[preferred], status="ok")
        if len(_REGISTRY) == 1:
            key = next(iter(_REGISTRY))
            return _REGISTRY[key], _provider_receipt(key, _REGISTRY[key], status="ok")
        env = _env_provider()
        if env is not None:
            return env, _provider_receipt("env_openai_compatible", env, status="ok")
        return None, _hash_receipt()
    provider = _REGISTRY.get(name)
    if provider is None:
        return None, _hash_receipt(reason="provider_not_registered")
    return provider, _provider_receipt(name, provider, status="ok")


def _provider_receipt(name: str, provider: RegisteredProvider, *, status: str) -> dict[str, Any]:
    out: dict[str, Any] = {
        "provider": name,
        "kind": "external",
        "status": status,
        "reason_codes": [],
    }
    for attr, key in (
        ("model", "model"), ("dims", "dims"), ("timeout_ms", "timeout_ms"),
        ("model_id", "model_id"), ("version", "version"), ("dim", "dims"),
    ):
        value = getattr(provider, attr, None)
        if value is not None:
            out[key] = value
    return out


def embedding_failure_reason(error: Exception) -> str:
    # Provider exceptions may contain endpoint URLs, request bodies or credentials.
    if isinstance(error, ProviderUnavailable) and str(error) in {
        "embedding_bad_response",
        "embedding_bad_vector",
        "embedding_dims_mismatch",
        "embedding_empty_vector",
        "embedding_identity_mismatch",
        "embedding_local_assets_invalid",
        "embedding_local_runtime_missing",
        "embedding_nonfinite_vector",
    }:
        return str(error)
    return "embedding_provider_error"


def degraded_receipt(receipt: dict[str, Any], reason: str) -> dict[str, Any]:
    out = _hash_receipt(status="degraded", reason=reason)
    out["requested_provider"] = receipt.get("provider")
    return out
