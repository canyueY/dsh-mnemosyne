# -*- coding: utf-8 -*-
"""Subprocess crash hook for the 035/036 executor. Not a production entry."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    from cognitive_memory.storage.migrate_035_036 import execute_035_036

    phase_name = os.environ["M035_CRASH"]

    def phase(name: str) -> None:
        if name == phase_name:
            os._exit(91)

    execute_035_036(
        Path(os.environ["M035_DB"]),
        expected_sha256=os.environ["M035_SHA"],
        source_label="offline-synthetic",
        phase=phase,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
