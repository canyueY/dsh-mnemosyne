# -*- coding: utf-8 -*-
"""Plan a trust registration. Writing the production registry is refused."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_activation import inspect_registry, production_key_plan, refuse_production_registry
from cognitive_memory.storage.trust_registry import register_anchor


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--public-record", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    for line in production_key_plan():
        print(line)
    if not args.write:
        return 0
    if args.registry is None or args.public_record is None:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    refuse_production_registry(args.registry)
    record = json.loads(args.public_record.read_text(encoding="utf-8"))
    if "private_key" in record or "seed" in record or "signature_seed" in record:
        raise IsolatedMigrationError("private_key_not_accepted", committed=False)
    register_anchor(args.registry, record, mode=record["governance_mode"])
    print(json.dumps(inspect_registry(args.registry), sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except IsolatedMigrationError as exc:
        print(str(exc))
        sys.exit(2)
