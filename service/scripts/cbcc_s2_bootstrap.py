# -*- coding: utf-8 -*-
"""CLI for the one-shot S2 isolation-bank bootstrap. Production paths are refused."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.bootstrap_bank import BootstrapError, apply, inspect, plan, retire, verify


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CBCC S2 isolated test-bank bootstrap")
    parser.add_argument("command", choices=("plan", "verify", "apply", "inspect", "retire"))
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--database", required=True)
    args = parser.parse_args(argv)
    commands = {"plan": plan, "verify": verify, "apply": apply, "inspect": inspect, "retire": retire}
    try:
        result = commands[args.command](Path(args.database), Path(args.manifest))
    except BootstrapError as exc:
        json.dump({"ok": False, "code": exc.code}, sys.stdout)
        sys.stdout.write("\n")
        return 2
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
