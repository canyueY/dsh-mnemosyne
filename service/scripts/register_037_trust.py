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


def _command(argv: list[str]) -> int:
    from cognitive_memory.storage.provisioning import (
        apply_registry,
        load_session,
        preview_registry,
        reconcile,
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["plan", "validate", "preview", "apply", "inspect", "reconcile"])
    parser.add_argument("--session", type=Path)
    parser.add_argument("--registry", type=Path)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--confirm-rehearsal", default="")
    args = parser.parse_args(argv)
    if args.confirm:
        print("production_registry_not_confirmed")
        return 2
    if args.command == "plan":
        for line in production_key_plan():
            print(line)
        return 0
    if args.session is None:
        raise IsolatedMigrationError("provisioning_state_invalid", committed=False)
    if args.registry is not None:
        refuse_production_registry(args.registry)
    if args.command == "validate":
        session = load_session(args.session)
        print(session["state"])
        return 0
    if args.command == "preview":
        print(json.dumps(preview_registry(args.session), sort_keys=True))
        return 0
    if args.command == "inspect":
        if args.registry is None:
            raise IsolatedMigrationError("trust_anchor_missing", committed=False)
        print(json.dumps(inspect_registry(args.registry), sort_keys=True))
        return 0
    if args.command == "reconcile":
        print(reconcile(args.session)["state"])
        return 0
    apply_registry(args.session, confirmed=args.confirm_rehearsal)
    print("REGISTERED")
    return 0


def main(argv: list[str] | None = None) -> int:
    received = list(sys.argv[1:] if argv is None else argv)
    if received and received[0] in {"plan", "validate", "preview", "apply", "inspect", "reconcile"}:
        return _command(received)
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
