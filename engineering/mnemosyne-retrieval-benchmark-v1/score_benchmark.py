"""Run the v1 retrieval benchmark against checkout source and a fresh synthetic Bank."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack, closing
from datetime import datetime
from hashlib import sha256
from itertools import count
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SERVICE_SRC = ROOT / "service" / "src"
MA = HERE.parent / "mnemosyne-retrieval-quality" / "ACCEPTANCE_CASES.json"
GOLDEN = ROOT / "service/tests/cognitive/fixtures/golden_samples.json"
NOW = "2026-11-27T00:00:00+00:00"
K = 5
VARIANTS = ("original", "paraphrase-1", "paraphrase-2", "paraphrase-3", "colloquial", "noise")
GOLD_KEYS = {
    "fact_user_preference": ("gold.preference",),
    "inference_agent_guess": ("gold.inference",),
    "external_import": ("gold.external",),
    "conflict_food_pair": ("gold.spicy", "gold.no-spicy"),
    "unknown_vague": ("gold.vague",),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_benchmark():
    data = read_json(HERE / "benchmark.json")
    golden = read_json(GOLDEN)["samples"]
    origins = [row["id"] for row in read_json(MA)["cases"]] + [row["id"] for row in golden]
    queries = data["queries"]
    records = [row["id"] for row in data["corpus"]] + [
        key for row in golden for key in GOLD_KEYS[row["id"]]
    ]
    record_ids = set(records)
    query_ids = {row["id"] for row in queries}
    if len(record_ids) != len(records) or len(query_ids) != len(queries):
        raise ValueError("Fixture IDs must be unique")
    if not 120 <= len(queries) <= 200:
        raise ValueError("Query count outside the v1 target")
    for origin in origins:
        if any(f"{origin}-{variant}" not in query_ids for variant in VARIANTS):
            raise ValueError(f"Missing variants for {origin}")
    corrected = {
        row["id"]: row["superseded_by"] for row in data["corpus"] if "superseded_by" in row
    }
    if not set(corrected.values()) <= record_ids or set(corrected.values()) & corrected.keys():
        raise ValueError("Unknown or itself superseded replacement")
    for row in queries:
        expected, forbidden = set(row["expected_ids"]), set(row["forbidden_ids"])
        if not (expected | forbidden) <= record_ids or expected & forbidden:
            raise ValueError(f"Invalid evidence IDs for {row['id']}")
        if row["source"] not in {"constructed", "real"} or not row["query"].strip():
            raise ValueError(f"Invalid source or empty query for {row['id']}")
        if row["type"] == "superseded_adversarial" and (
            not forbidden or any(corrected.get(old) not in expected for old in forbidden)
        ):
            raise ValueError(f"Invalid old/current pairing for {row['id']}")
        if row["type"] == "unseen_adversarial" and (expected or forbidden):
            raise ValueError(f"Unseen query must have empty expectations: {row['id']}")
    totals = Counter(row["type"] for row in queries)
    if min(totals["superseded_adversarial"], totals["unseen_adversarial"]) < 10:
        raise ValueError("Each adversarial class needs at least ten queries")
    if len({row["query"] for row in queries}) != len(queries):
        raise ValueError("Duplicate query text")
    return data, golden, origins


def score_query(query, ranked_ids):
    top = ranked_ids[:K]
    expected = set(query["expected_ids"])
    matched = expected.intersection(top)
    leaked = sorted(set(query["forbidden_ids"]).intersection(top))
    rank = next((i for i, item in enumerate(top, 1) if item in expected), None)
    return {
        **query,
        "recall_at_5": len(matched) / len(expected) if expected else None,
        "reciprocal_rank": (1 / rank if rank else 0) if expected else None,
        "hit": bool(matched) if expected else None,
        "all_expected_hit": matched == expected if expected else None,
        "forbidden_hits": leaked,
        "any_candidate_for_empty_expectation": bool(top) if not expected else None,
    }


def summarize(rows):
    positive = [row for row in rows if row["recall_at_5"] is not None]
    old = [row for row in rows if row.get("type") == "superseded_adversarial"]
    unseen = [row for row in rows if row.get("type") == "unseen_adversarial"]
    old_errors = sum(bool(row["forbidden_hits"]) for row in old)
    unseen_errors = sum(bool(row["any_candidate_for_empty_expectation"]) for row in unseen)
    return {
        "queries": len(rows),
        "scored_queries": len(positive),
        "recall_at_5": sum(row["recall_at_5"] for row in positive) / len(positive) if positive else None,
        "mrr_at_5": sum(row["reciprocal_rank"] for row in positive) / len(positive) if positive else None,
        "old_fact_false_recall_count": old_errors,
        "old_fact_queries": len(old),
        "old_fact_false_recall_rate": old_errors / len(old) if old else None,
        "unseen_false_answer_proxy_count": unseen_errors,
        "unseen_queries": len(unseen),
        "unseen_false_answer_proxy_rate": unseen_errors / len(unseen) if unseen else None,
    }


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        current = datetime.fromisoformat(NOW)
        return current.astimezone(tz) if tz else current.replace(tzinfo=None)


def measure(data, golden, *, embedding_environment=None):
    sys.path.insert(0, str(SERVICE_SRC))
    from cognitive_memory.cognition.conflict import record_conflict
    from cognitive_memory.core.service import MemoryService
    from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn, ObservationIn
    from cognitive_memory.events.bus import EventBus
    from cognitive_memory.identity import ensure_default_principals
    from cognitive_memory.memory.banks import ensure_default_banks
    from cognitive_memory.retrieval.embedding_adapter import resolve_embedding_provider
    from cognitive_memory.retrieval.pipeline import run_retrieve
    from cognitive_memory.storage.db import Database

    ids = {}
    observation_keys = {}
    sequence = count(1)

    with TemporaryDirectory() as temp, ExitStack() as stack:
        env = {key: value for key, value in os.environ.items() if not key.startswith("DSH_MEMORY_EMBEDDING_")}
        env.update(embedding_environment or {})
        stack.enter_context(patch.object(os, "environ", env))
        stack.enter_context(patch("cognitive_memory.core.service.datetime", FixedClock))
        stack.enter_context(patch("cognitive_memory.domain.spatiotemporal.datetime", FixedClock))
        for module in ("core.service", "memory.shallow"):
            stack.enter_context(patch(
                f"cognitive_memory.{module}.new_id", lambda prefix: f"{prefix}_{next(sequence):020d}"
            ))
        provider, receipt = resolve_embedding_provider(None)
        if not embedding_environment and provider is not None:
            raise RuntimeError("Baseline must run with the offline hash provider")
        if embedding_environment and (provider is None or receipt["kind"] != "external"):
            raise RuntimeError("Treatment must resolve the configured model provider")
        db = stack.enter_context(closing(Database(Path(temp) / "benchmark.db")))
        db.ensure_schema()
        ensure_default_principals(db)
        ensure_default_banks(db)
        service = MemoryService(db, EventBus())

        def seed(key, observation, proposal):
            obs = service.capture_observation(ObservationIn(**observation))
            observation_keys[obs.id] = key
            mem = service.propose_memory(MemoryProposeIn(**proposal, source_ids=[obs.id]))
            ids[key] = mem.id
            return mem

        seeded = {}
        for row in data["corpus"]:
            seeded[row["id"]] = seed(
                row["id"],
                {"source_kind": "user_statement", "content": row["observation"], "producer": "benchmark-v1"},
                {"type": "semantic", "content": row["memory"], "status": "candidate"},
            )
        for row in data["corpus"]:
            if replacement := row.get("superseded_by"):
                old = seeded[row["id"]]
                service.link_memories(from_id=ids[replacement], to_id=old.id, relation="supersedes")
                service.update_memory(old.id, MemoryUpdateIn(status="superseded", expected_version=old.version))
                if service.get_memory(old.id)["status"] != "superseded":
                    raise RuntimeError(f"Supersession failed: {row['id']}")
        for sample in golden:
            specs = (sample["a"], sample["b"]) if sample["kind"] == "conflict" else (sample,)
            for key, spec in zip(GOLD_KEYS[sample["id"]], specs, strict=True):
                # The golden inference test intentionally proposes without evidence and is coerced.
                # Keep that behavior in the fixture and record the source observation separately.
                if sample["kind"] == "inference":
                    obs = service.capture_observation(ObservationIn(**spec["observation"]))
                    observation_keys[obs.id] = key
                    mem = service.propose_memory(MemoryProposeIn(**spec["propose"], source_ids=[]))
                    if mem.status.value != "candidate":
                        raise RuntimeError("Unsupported inference unexpectedly left candidate state")
                    ids[key] = mem.id
                else:
                    seed(key, spec["observation"], spec["propose"])
        for left, right in (("MA04.1", "MA04.2"), ("gold.spicy", "gold.no-spicy")):
            result = record_conflict(service, ids[left], ids[right], note="benchmark fixture")
            if not result["ok"]:
                raise RuntimeError(f"Could not seed conflict: {left}")

        key_by_id = {mid: key for key, mid in ids.items()}
        rows = []
        for query in data["queries"]:
            out = run_retrieve(service, query=query["query"], limit=K, mode="current", force=True)
            if out["status"] not in {"FOUND", "PARTIAL", "NO_MATCH"}:
                raise RuntimeError(f"{query['id']}: unexpected retrieval status {out['status']}")
            if embedding_environment:
                channels = {channel["name"]: channel for channel in out["trace"]["channels"]}
                assist = channels.get("semantic_assist", {}).get("embedding")
                fusion = channels.get("fusion_rrf")
                if assist is not None and (assist["kind"] != "external" or assist["status"] != "ok"):
                    raise RuntimeError(f"{query['id']}: treatment assist fell back to hash")
                if out["items"] and (
                    fusion is None or fusion["embedding_kind"] != "provider"
                    or fusion.get("model_id") != receipt["model_id"]
                    or fusion.get("version") != receipt["version"]
                ):
                    raise RuntimeError(f"{query['id']}: treatment fusion did not use the pinned model")
            top = []
            for hit in out["items"][:K]:
                key = key_by_id.get(hit["id"])
                # Attribute derived copies without reordering or deduplicating ranks.
                if key is None:
                    sources = {observation_keys[obs] for obs in hit["source_ids"] if obs in observation_keys}
                    if len(sources) == 1:
                        key = sources.pop()
                top.append({"memory_id": hit["id"], "fixture_id": key, "type": hit["type"], "score": hit["score"]})
            rows.append({
                **score_query(query, [hit["fixture_id"] for hit in top]),
                "status": out["status"],
                "expected_memory_ids": [ids[key] for key in query["expected_ids"]],
                "forbidden_memory_ids": [ids[key] for key in query["forbidden_ids"]],
                "top_k": top,
            })
    return rows, ids, receipt


def fingerprint_source():
    digest = sha256()
    for path in sorted((SERVICE_SRC / "cognitive_memory").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            digest.update(path.relative_to(SERVICE_SRC).as_posix().encode("utf-8") + b"\0")
            digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Write report JSON instead of printing it")
    args = parser.parse_args()
    data, golden, origins = load_benchmark()
    source_digest = fingerprint_source()
    rows, memory_ids, provider = measure(data, golden)
    if source_digest != fingerprint_source():
        raise RuntimeError("Service source changed during the benchmark run")
    types = sorted({row["type"] for row in rows})
    report = {
        "benchmark_version": data["version"],
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "checkout_service_source_sha256": source_digest,
        "input_sha256": {
            path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()).hexdigest()
            for path in (HERE / "benchmark.json", MA, GOLDEN, Path(__file__).resolve())
        },
        "python": sys.version.split()[0],
        "sqlite": sqlite3.sqlite_version,
        "fixture_clock": NOW,
        "provider": provider,
        "mode": "current",
        "forced": True,
        "k": K,
        "origins": origins,
        "source_counts": dict(Counter(row["source"] for row in rows)),
        "fixture_memory_ids": memory_ids,
        "metrics": summarize(rows),
        "metrics_by_type": {kind: summarize([row for row in rows if row["type"] == kind]) for kind in types},
        "queries": rows,
    }
    serialized = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(serialized)
    else:
        sys.stdout.buffer.write(serialized.encode("utf-8"))


if __name__ == "__main__":
    main()
