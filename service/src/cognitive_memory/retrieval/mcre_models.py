"""Pinned, offline-only English BGE and DeepSeek BPE for U2."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from cognitive_memory.retrieval.semantic import ProviderUnavailable

BGE_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
TOKENIZER_VERSION = "c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b"
_BGE_FILES = {
    "config.json": "094f8e891b932f2000c92cfc663bac4c62069f5d8af5b5278c4306aef3084750",
    "model.safetensors": "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad",
    "special_tokens_map.json": "b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3",
    "tokenizer_config.json": "9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3",
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3",
}


def _verify(file, expected):
    digest = sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ProviderUnavailable("mcre_asset_hash_mismatch")


@lru_cache(maxsize=2)
def tokenizer_file(path):
    try:
        from tokenizers import Tokenizer

        _verify(path, TOKENIZER_VERSION)
        tokenizer = Tokenizer.from_file(str(path))
        tokenizer.no_truncation()
        tokenizer.no_padding()
        return tokenizer
    except (ImportError, OSError, ValueError) as exc:
        raise ProviderUnavailable("mcre_tokenizer_unavailable") from exc


@lru_cache(maxsize=1)
def _bge(path):
    try:
        import torch
        from transformers import AutoModel, AutoTokenizer

        for name, expected in _BGE_FILES.items():
            _verify(path / name, expected)
        tokenizer = AutoTokenizer.from_pretrained(path, use_fast=True, local_files_only=True, trust_remote_code=False)
        model = AutoModel.from_pretrained(path, use_safetensors=True, local_files_only=True, trust_remote_code=False)
        return torch, tokenizer, model.to("cpu").eval()
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        raise ProviderUnavailable("mcre_bge_unavailable") from exc


def embed(path, texts):
    torch, tokenizer, model = _bge(Path(path))
    batch = tokenizer(texts, padding=True, truncation=True, max_length=512, return_tensors="pt")
    with torch.inference_mode():
        pooled = model(**batch).last_hidden_state[:, 0]
        return torch.nn.functional.normalize(pooled, p=2, dim=1).tolist()
