"""Reproduce the CCA-0 selected baseline in a fresh synthetic workspace."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
SERVICE = ROOT / "service"
PYTHON = SERVICE / ".venv/Scripts/python.exe"
BENCHMARK = ROOT / "engineering/mnemosyne-retrieval-benchmark-v1/score_benchmark.py"
TESTS = tuple(
    f"tests/unit/test_{name}.py"
    for name in (
        "foundation_t6", "consolidation_round", "consolidation_discard",
        "tms_propagate_authz", "claim_temporal", "p6_propensity_schedule",
        "activation_reclassification_guard", "startup_read_only",
    )
)


def fingerprints():
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in (SERVICE / "src", SERVICE / "tests")
        for p in folder.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("DSH_MEMORY_", "MNEMOSYNE_"))
        and key not in {"PYTHONPATH", "PYTHONUTF8"}
    }
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    before = fingerprints()
    with tempfile.TemporaryDirectory(prefix="cca0-", dir=ROOT) as scratch:
        env.update(LOCALAPPDATA=scratch, TEMP=scratch, TMP=scratch)
        selected = subprocess.run(
            [str(PYTHON), "-m", "pytest", *TESTS, "-q", "-p", "no:cacheprovider",
             f"--junitxml={output / 'baseline-junit.xml'}"],
            cwd=SERVICE, env=env, capture_output=True, timeout=120,
        )
        benchmark = subprocess.run(
            [str(PYTHON), str(BENCHMARK), "--output", str(output / "baseline-t1.json")],
            cwd=ROOT, env=env, capture_output=True, timeout=180,
        )
    (output / "baseline-pytest.log").write_bytes(selected.stdout + selected.stderr)
    (output / "baseline-t1.log").write_bytes(benchmark.stdout + benchmark.stderr)
    current = json.loads((output / "baseline-t1.json").read_text(encoding="utf-8")) if benchmark.returncode == 0 else {}
    original = json.loads((BENCHMARK.parent / "baseline.json").read_text(encoding="utf-8"))
    receipt = {
        "node_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "source_and_tests": before,
        "unchanged": before == fingerprints(),
        "pytest_exit": selected.returncode,
        "benchmark_exit": benchmark.returncode,
        "query_rows_equal": current.get("queries") == original["queries"],
        "metrics_equal": current.get("metrics") == original["metrics"],
        "tests": TESTS,
    }
    (output / "baseline-snapshot.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in receipt.items() if k != "source_and_tests"}))
    return int(not (receipt["unchanged"] and receipt["query_rows_equal"] and receipt["metrics_equal"]
                   and selected.returncode == benchmark.returncode == 0))


if __name__ == "__main__":
    raise SystemExit(main())
