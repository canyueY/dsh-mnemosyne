"""Small synthetic CCA-1 mechanism measurements; no Bank or network."""
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import sys
import time
import tracemalloc

from cognitive_memory.claims.temporal_projection import ClaimVersionRef, TimeInterval, project_claim_versions
from cognitive_memory.evidence.lineage import LineageNode, LineageRef, independent_origins


def measure(operation, repeats=9):
    samples = []
    for _ in range(repeats):
        start = time.perf_counter_ns()
        operation()
        samples.append((time.perf_counter_ns() - start) / 1e6)
    tracemalloc.start()
    try:
        operation()
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {"median_ms": statistics.median(samples), "max_ms": max(samples),
            "python_peak_bytes": peak_bytes, "repeats": repeats}


def lineage(size):
    refs = [LineageRef(str(i), "synthetic", "1") for i in range(size)]
    nodes = {refs[0]: LineageNode(refs[0], origin_group="root")}
    for index, ref in enumerate(refs[1:], 1):
        nodes[ref] = LineageNode(ref, (refs[index - 1], refs[0]))

    def query():
        result = independent_origins(refs[-1], nodes.get, lambda: True,
                                     max_nodes=size, max_depth=size, max_edges=2 * size)
        assert result.groups == {"root"}

    return measure(query)


def temporal(size):
    at = datetime(2026, 6, 1, tzinfo=timezone.utc)
    interval = TimeInterval(at, open_end=True)
    records = tuple(ClaimVersionRef(str(i), "synthetic", 1, interval, interval)
                    for i in range(size))

    def query():
        result = project_claim_versions(records, valid_at=at, known_at=at,
                                        authorized_now=lambda _: True,
                                        recheck_snapshot=lambda: True)
        assert len(result) == size

    return measure(query)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    report = {
        "experiment_id": "cca1-mechanisms-synthetic-v1",
        "python": sys.version.split()[0],
        "seed": None,
        "input": "deterministic in-memory fixtures",
        "notes": "Fixture creation excluded. Max of nine is not a tail percentile. Memory is tracemalloc peak, not process RSS.",
        "runs": [{"objects": n, "lineage": lineage(n), "temporal": temporal(n)} for n in (100, 1000, 10000)],
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
