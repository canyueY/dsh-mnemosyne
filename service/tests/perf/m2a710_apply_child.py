# -*- coding: utf-8 -*-
"""Child for an admitted 037 kill. The parent must terminate this process."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from cognitive_memory.storage.admitted_037 import execute_admitted_037


def main() -> int:
    stage = sys.argv[1]
    base = Path(sys.argv[2])
    observed = sys.argv[3]

    def park() -> None:
        (base / "ready").write_text(stage, encoding="utf-8")
        time.sleep(60)

    hooks = {"after_claim": park} if stage == "before_commit" else {"after_commit": park}
    execute_admitted_037(
        base / "memory.db",
        json.loads((base / "permit.json").read_text(encoding="utf-8")),
        json.loads((base / "execution.json").read_text(encoding="utf-8")),
        json.loads((base / "operation.json").read_text(encoding="utf-8")),
        trust_path=base / "trust.json",
        observed_commit=observed,
        audit_path=base / "audit.jsonl",
        ledger_path=base / "ledger.db",
        **hooks,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
