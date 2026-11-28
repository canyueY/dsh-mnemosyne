"""Opt-in CPU embeddings for one pinned BAAI model snapshot."""

from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from cognitive_memory.retrieval.semantic import ProviderUnavailable

BGE_NAME = "bge-small-zh-v1.5"
BGE_REVISION = "7999e1d3359715c523056ef9478215996d62a620"
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："
ASSETS = {
    "config.json": "3853a7979202c348751b753e36f579c41d8da7d36af617d3d907e1fc9b441f2a",
    "model.safetensors": "354763b9b1357bc9c44f62c6be2276321081ed2567773608c0d0785b61d5a026",
    "special_tokens_map.json": "b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3",
    "tokenizer_config.json": "e6f3b96db926a37d4039995fbf5ad17de158dfb8f6343d607e4dbaad18d75f5a",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
    "vocab.txt": "45bbac6b341c319adc98a532532882e91a9cefc0329aa57bac9ae761c27b291c",
}


def _verify_assets(directory: Path) -> None:
    for name, expected in ASSETS.items():
        digest = sha256()
        try:
            with (directory / name).open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(block)
        except OSError:
            raise ProviderUnavailable("embedding_local_assets_invalid") from None
        if digest.hexdigest() != expected:
            raise ProviderUnavailable("embedding_local_assets_invalid")


@lru_cache(maxsize=1)
def _load_model(directory: Path):
    _verify_assets(directory)
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer
    except ImportError:
        raise ProviderUnavailable("embedding_local_runtime_missing") from None
    tokenizer = AutoTokenizer.from_pretrained(
        directory, use_fast=True, local_files_only=True, trust_remote_code=False
    )
    model = AutoModel.from_pretrained(
        directory, use_safetensors=True, local_files_only=True, trust_remote_code=False
    )
    return torch, tokenizer, model.to("cpu").eval()


class LocalBgeEmbedding:
    model_id = "BAAI/bge-small-zh-v1.5"
    version = BGE_REVISION
    dim = 512

    def __init__(self, model_dir: Path) -> None:
        self._directory = Path(model_dir).resolve()

    def embed_query(self, text: str) -> list[float]:
        return self._encode(QUERY_INSTRUCTION + text)

    def embed_document(self, text: str) -> list[float]:
        return self._encode(text)

    def _encode(self, text: str) -> list[float]:
        torch, tokenizer, model = _load_model(self._directory)
        features = tokenizer(text, truncation=True, max_length=512, return_tensors="pt")
        with torch.inference_mode():
            pooled = model(**features).last_hidden_state[:, 0]
            normalized = torch.nn.functional.normalize(pooled, p=2, dim=1)
        return normalized[0].tolist()
