import hashlib
import json
import sqlite3

import pytest

from cognitive_memory.retrieval.embedding_backfill import backfill


class FixtureProvider:
    model_id = "test-model"
    version = "test-commit"
    dim = 2

    def __init__(self):
        self.calls = []

    def embed_document(self, text):
        self.calls.append(text)
        return [0.5, 0.5]


def _source(path):
    rows = [
        {"source_system": "mnemosyne", "source_record_id": str(i), "content": {"text": text},
         "extensions": {"bank_id": "personal"}}
        for i, text in enumerate(("first", "second", "first"))
    ]
    path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    return path


def test_checkpoint_resumes_and_samples_same_vector_for_same_text(tmp_path):
    source = _source(tmp_path / "source.jsonl")
    store = tmp_path / "test.mnemo-vectors.sqlite3"
    provider = FixtureProvider()
    first = backfill(source, store, provider, max_new=1)
    assert first["covered"] == 1 and not first["complete"]
    resumed = backfill(source, store, provider)
    assert resumed["covered"] == 3 and resumed["new_records"] == 2
    assert provider.calls == ["first", "second"]
    checked = backfill(source, store, FixtureProvider(), verify=3)
    assert checked["new_records"] == 0 and checked["verified"] == 3
    assert checked["unique_texts"] == 2


def test_changed_snapshot_or_model_refuses_sidecar_reuse(tmp_path):
    source = _source(tmp_path / "source.jsonl")
    store = tmp_path / "test.mnemo-vectors.sqlite3"
    provider = FixtureProvider()
    backfill(source, store, provider, max_new=1)
    provider.version = "different-version"
    with pytest.raises(ValueError, match="identity"):
        backfill(source, store, provider)
    provider.version = "test-commit"
    source.write_bytes(source.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="identity"):
        backfill(source, store, provider)


def test_unrelated_db_is_never_adopted_as_a_sidecar(tmp_path):
    source = _source(tmp_path / "source.jsonl")
    store = tmp_path / "unrelated.mnemo-vectors.sqlite3"
    db = sqlite3.connect(store)
    db.execute("CREATE TABLE memories (id INTEGER)")
    db.close()
    before = hashlib.sha256(store.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="sidecar"):
        backfill(source, store, FixtureProvider())
    assert hashlib.sha256(store.read_bytes()).hexdigest() == before
