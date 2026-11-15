# -*- coding: utf-8 -*-
"""Show the production key plan. This command does not generate a production key."""
from __future__ import annotations

import argparse
import sys

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_activation import production_key_plan, refuse_production_generation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-production-keys", action="store_true")
    args = parser.parse_args(argv)
    for line in production_key_plan():
        print(line)
    if args.confirm_production_keys:
        refuse_production_generation()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except IsolatedMigrationError as exc:
        print(str(exc))
        sys.exit(2)
