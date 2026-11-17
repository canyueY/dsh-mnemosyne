# -*- coding: utf-8 -*-
"""Authorized 035/036 entry. There is no switch that skips authorization."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.storage.authorize_035_036 import AuthorizationError
from cognitive_memory.storage.production_035_036 import execute_authorized_035_036
from cognitive_memory.storage.production_guard import sha256_file


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply or roll back 035/036 with a separate permit. Refuses an unbound live path.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--permit", required=True)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--executor", required=True, help="Path of migrate_035_036.py to hash")
    parser.add_argument("--executor-id", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--audit", required=True)
    args = parser.parse_args(argv)
    permit = json.loads(Path(args.permit).read_text(encoding="utf-8"))
    approval = json.loads(Path(args.approval).read_text(encoding="utf-8"))
    try:
        result = execute_authorized_035_036(
            Path(args.db),
            permit,
            approval,
            observed_commit=args.commit,
            observed_executor_sha256=sha256_file(Path(args.executor)),
            executor_id=args.executor_id,
            ledger_path=Path(args.ledger),
            audit_path=Path(args.audit),
        )
    except AuthorizationError as exc:
        print(json.dumps({"ok": False, "error": exc.code, "committed": False}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
