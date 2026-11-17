# -*- coding: utf-8 -*-
"""Child process for closure crashes. It does not delete inbox rows."""
from __future__ import annotations

import os
import sys

os.environ["M2A81_CRASH"] = sys.argv[2]

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import process_bank


def main() -> None:
    ctx = build_context(data_dir=sys.argv[1], token="node-token")
    process_bank(ctx.db, sys.argv[3] if len(sys.argv) > 3 else "bank-b")


if __name__ == "__main__":
    main()
