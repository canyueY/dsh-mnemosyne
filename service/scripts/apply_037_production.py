# -*- coding: utf-8 -*-
"""Production rehearsal entry for 037. Refuses the live database. No migration-id argument."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import execute_production_037
from cognitive_memory.storage.production_guard import ProductionMigrationForbidden


def _head() -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply or roll back only 037 under a bound permit")
    parser.add_argument("--db", required=True)
    parser.add_argument("--permit", required=True)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--audit", required=True)
    parser.add_argument("--ledger", required=True)
    args = parser.parse_args(argv)
    try:
        permit = json.loads(Path(args.permit).read_text(encoding="utf-8"))
        approval = json.loads(Path(args.approval).read_text(encoding="utf-8"))
        result = execute_production_037(
            Path(args.db),
            permit,
            approval,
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
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
