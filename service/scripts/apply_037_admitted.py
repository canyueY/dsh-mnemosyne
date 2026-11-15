# -*- coding: utf-8 -*-
"""Admitted 037 entry. Refuses to run unless both signatures and a trust file match."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cognitive_memory.storage.admitted_037 import execute_admitted_037
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_guard import ProductionMigrationForbidden


def _head() -> str:
    proc = subprocess.run(["git", "rev-parse", "HEAD"], check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply or roll back only 037 after admission")
    parser.add_argument("--db", required=True)
    parser.add_argument("--permit", required=True)
    parser.add_argument("--execution-approval", required=True)
    parser.add_argument("--operation-approval", required=True)
    parser.add_argument("--trust", required=True)
    parser.add_argument("--audit", required=True)
    parser.add_argument("--ledger", required=True)
    args = parser.parse_args(argv)
    try:
        result = execute_admitted_037(
            Path(args.db),
            json.loads(Path(args.permit).read_text(encoding="utf-8")),
            json.loads(Path(args.execution_approval).read_text(encoding="utf-8")),
            json.loads(Path(args.operation_approval).read_text(encoding="utf-8")),
            trust_path=Path(args.trust),
            observed_commit=_head(),
            audit_path=Path(args.audit),
            ledger_path=Path(args.ledger),
        )
    except ProductionMigrationForbidden as exc:
        print(json.dumps({"error": str(exc), "committed": False}, ensure_ascii=False))
        return 3
    except IsolatedMigrationError as exc:
        print(json.dumps({
            "error": str(exc),
            "committed": exc.committed,
            "durable": exc.durable,
        }, ensure_ascii=False))
        return 2
    print(json.dumps({"outcome": result["outcome"], "permit_state": result["permit_state"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
