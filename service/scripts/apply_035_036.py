# -*- coding: utf-8 -*-
"""Apply 035 then 036 on one explicit database path. Refuses the live production file."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.storage.migrate_035_036 import Migration035Error, execute_035_036
from cognitive_memory.storage.production_guard import ProductionMigrationForbidden


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Apply 035 then 036. There is no live-database override.")
    parser.add_argument("--db", required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--source-label", required=True)
    parser.add_argument("--backup-dir", default="")
    args = parser.parse_args(argv)
    try:
        result = execute_035_036(
            Path(args.db),
            expected_sha256=args.expected_sha256,
            source_label=args.source_label,
            backup_dir=Path(args.backup_dir) if args.backup_dir else None,
        )
    except ProductionMigrationForbidden as exc:
        print(json.dumps({"ok": False, "error": str(exc), "committed": False}, ensure_ascii=False))
        return 3
    except Migration035Error as exc:
        print(json.dumps({"ok": False, "error": exc.code, "committed": exc.committed}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
