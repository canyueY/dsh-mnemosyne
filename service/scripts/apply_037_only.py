# -*- coding: utf-8 -*-
"""Controlled entry for 037 only. There is no migration-id argument and no all-migrations fallback."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.storage.isolated_037 import (
    IsolatedMigrationError,
    apply_recorded_index,
    rollback_recorded_index,
)
from cognitive_memory.storage.production_guard import ProductionMigrationForbidden


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply or roll back only 037_events_recorded_index")
    parser.add_argument("--db", required=True)
    parser.add_argument("--expect-volume", required=True)
    parser.add_argument("--expect-file-index", required=True, type=int)
    parser.add_argument("--expect-size", required=True, type=int)
    parser.add_argument("--rollback", action="store_true")
    args = parser.parse_args(argv)
    expected = {
        "volume_serial": args.expect_volume,
        "file_index": args.expect_file_index,
        "size": args.expect_size,
    }
    try:
        if args.rollback:
            result = rollback_recorded_index(Path(args.db), expected)
        else:
            result = apply_recorded_index(Path(args.db), expected)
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
