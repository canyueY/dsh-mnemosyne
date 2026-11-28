"""Run the pinned BGE treatment and checkpoint rehearsal on isolated fixtures."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from score_benchmark import HERE, SERVICE_SRC, fingerprint_source, load_benchmark, measure, read_json, summarize

sys.path.insert(0, str(SERVICE_SRC))

from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, ObservationIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity import ensure_default_principals
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.migration.export_interchange import export_interchange_jsonl, memories_to_interchange
from cognitive_memory.retrieval.embedding_adapter import ENV_LOCAL_DIR, ENV_NAME
from cognitive_memory.retrieval.embedding_backfill import backfill
from cognitive_memory.retrieval.local_bge import BGE_NAME, LocalBgeEmbedding
from cognitive_memory.storage.db import Database


def rehearse_backfill(provider):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        bank = root / "memory.db"
        source = root / "fixture.jsonl"
        output = root / "fixture.mnemo-vectors.sqlite3"
        with closing(Database(bank)) as db:
            db.ensure_schema()
            ensure_default_principals(db)
            ensure_default_banks(db)
            service = MemoryService(db, EventBus())
            for i in range(50):
                topic = i % 45
                text = f"演练工位 {topic:02d} 的借用登记保存在测试档案柜。"
                obs = service.capture_observation(ObservationIn(
                    source_kind="system", content=text, producer="t2-backfill-fixture",
                ))
                service.propose_memory(MemoryProposeIn(
                    type="semantic", status="candidate", content=text,
                    source_ids=[obs.id], metadata={"allow_forward": True},
                ))
            records = memories_to_interchange(service, limit=50)
            if len(records) != 50:
                raise RuntimeError(f"Expected 50 forwardable fixture records, got {len(records)}")
            export_interchange_jsonl(records, source)
        before = sha256(bank.read_bytes()).hexdigest()
        checkpoint = backfill(source, output, provider, max_new=17)
        resumed = backfill(source, output, provider)
        audited = backfill(source, output, provider, verify=50)
        unchanged = sha256(bank.read_bytes()).hexdigest() == before
        if (
            checkpoint["complete"] or checkpoint["covered"] != 17
            or resumed["new_records"] != 33 or not resumed["complete"]
            or audited["new_records"] or audited["verified"] != 50
            or audited["unique_texts"] != 45 or not unchanged
        ):
            raise RuntimeError("Backfill checkpoint, resume, deduplication or audit failed")
        return {
            "checkpoint": checkpoint, "resumed": resumed, "audit": audited,
            "fixture_bank_unchanged": unchanged,
        }


def compare(control, treatment):
    if (control["id"], control["expected_ids"], control["forbidden_ids"]) != (
        treatment["id"], treatment["expected_ids"], treatment["forbidden_ids"]
    ):
        raise ValueError("Arm alignment mismatch")
    fields = ("recall_at_5", "reciprocal_rank")
    changes = [
        treatment[field] - control[field] for field in fields if control[field] is not None
    ]
    if control["forbidden_ids"]:
        changes.append(len(control["forbidden_hits"]) - len(treatment["forbidden_hits"]))
    if control["any_candidate_for_empty_expectation"] is not None:
        changes.append(
            int(control["any_candidate_for_empty_expectation"])
            - int(treatment["any_candidate_for_empty_expectation"])
        )
    improved, regressed = any(x > 0 for x in changes), any(x < 0 for x in changes)
    outcome = "mixed" if improved and regressed else "win" if improved else "loss" if regressed else "tie"
    return {
        "id": control["id"],
        "type": control["type"],
        "outcome": outcome,
        "control": {field: control[field] for field in (*fields, "forbidden_hits", "any_candidate_for_empty_expectation", "top_k")},
        "treatment": {field: treatment[field] for field in (*fields, "forbidden_hits", "any_candidate_for_empty_expectation", "top_k")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new report path")
    model_dir = args.model_dir.resolve()
    data, golden, _ = load_benchmark()
    source_digest = fingerprint_source()
    started = perf_counter()
    control, _, _ = measure(data, golden)
    if control != read_json(HERE / "baseline.json")["queries"]:
        raise RuntimeError("Hash control no longer matches T1 per-query results")
    print("T1 hash control matched all rows", flush=True)

    rehearsal = rehearse_backfill(LocalBgeEmbedding(model_dir))
    print("Backfill resumed and verified 50 fixture records", flush=True)
    treatment, _, receipt = measure(data, golden, embedding_environment={
        ENV_NAME: BGE_NAME, ENV_LOCAL_DIR: str(model_dir),
    })
    rows = [compare(a, b) for a, b in zip(control, treatment, strict=True)]
    history = {}
    for key, arm in (("control", control), ("treatment", treatment)):
        kinds = sorted({row["type"] for row in arm})
        history[key] = {
            "metrics": summarize(arm),
            "by_type": {kind: summarize([row for row in arm if row["type"] == kind]) for kind in kinds},
        }
    if source_digest != fingerprint_source():
        raise RuntimeError("Service source changed during evaluation")
    passed = all(
        history["treatment"]["metrics"][key] >= history["control"]["metrics"][key]
        for key in ("recall_at_5", "mrr_at_5")
    )
    report = {
        "scope": "synthetic banks only; no live cutover",
        "model": receipt,
        "runtime": {package: version(package) for package in ("torch", "transformers", "safetensors")},
        "python": sys.version.split()[0],
        "elapsed_seconds": round(perf_counter() - started, 2),
        "checkout_service_source_sha256": source_digest,
        "t1_baseline_sha256": sha256((HERE / "baseline.json").read_bytes()).hexdigest(),
        "benchmark_sha256": sha256((HERE / "benchmark.json").read_bytes()).hexdigest(),
        "backfill": rehearsal,
        **history,
        "passes_recall_and_mrr_gate": passed,
        "outcomes": dict(Counter(row["outcome"] for row in rows)),
        "queries": rows,
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False, sort_keys=True)
        stream.write("\n")
    print(json.dumps(
        {key: report[key]["metrics"] for key in ("control", "treatment")} | {"passed": passed},
        sort_keys=True,
    ))
    return 0 if passed else 2


if __name__ == "__main__":
    sys.exit(main())
