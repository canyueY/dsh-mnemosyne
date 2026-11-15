# -*- coding: utf-8 -*-
"""Commit 037, then sleep before the execution audit is written."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from cognitive_memory.storage.production_037 import execute_production_037


def main() -> int:
    db, permit_path, approval_path, audit, commit = sys.argv[1:6]
    marker = Path(sys.argv[6])

    def pause() -> None:
        marker.write_text("committed", encoding="utf-8")
        time.sleep(30)

    execute_production_037(
        Path(db),
        json.loads(Path(permit_path).read_text(encoding="utf-8")),
        json.loads(Path(approval_path).read_text(encoding="utf-8")),
        observed_commit=commit,
        audit_path=Path(audit),
        after_commit=pause,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
