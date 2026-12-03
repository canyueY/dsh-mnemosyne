from pathlib import Path
from unittest.mock import patch

import pytest

from cognitive_memory.retrieval import embedding_adapter as adapter
from cognitive_memory.retrieval.local_bge import BGE_NAME, LocalBgeEmbedding
from cognitive_memory.retrieval.semantic import ProviderUnavailable


def test_local_bge_is_explicit_and_hash_override_remains_available():
    config = {adapter.ENV_NAME: BGE_NAME, adapter.ENV_LOCAL_DIR: str(Path("test-model"))}
    with patch.dict("os.environ", config):
        provider, receipt = adapter.resolve_embedding_provider(None)
        assert isinstance(provider, LocalBgeEmbedding)
        assert receipt["model_id"] == provider.model_id
        assert receipt["version"] == provider.version
        assert "test-model" not in str(receipt)
        assert adapter.resolve_embedding_provider("hash-ngram")[0] is None


def test_local_bge_requires_assets_and_does_not_call_http(tmp_path):
    with pytest.raises(ProviderUnavailable, match="embedding_local_assets_invalid"):
        LocalBgeEmbedding(tmp_path).embed_query("fixture")


def test_instruction_is_applied_only_to_query(tmp_path):
    provider = LocalBgeEmbedding(tmp_path)
    with patch.object(provider, "_encode", return_value=[0.0]) as encode:
        provider.embed_query("青桥")
        assert encode.call_args.args[0].endswith("：青桥")
        provider.embed_document("青桥")
        encode.assert_called_with("青桥")


def test_missing_path_does_not_select_external_adapter():
    env = {adapter.ENV_NAME: BGE_NAME, adapter.ENV_LOCAL_DIR: "", adapter.ENV_ENDPOINT: "https://fixture.invalid"}
    with patch.dict("os.environ", env):
        provider, receipt = adapter.resolve_embedding_provider(None)
    assert provider is None
    assert receipt["status"] == "degraded"
    assert receipt["reason_codes"] == ["embedding_local_assets_missing"]
