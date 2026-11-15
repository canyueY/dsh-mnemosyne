# -*- coding: utf-8 -*-
"""Sign a rehearsal 037 package. The command receives anchor ids, never key bytes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.admitted_037 import PRODUCTION_PURPOSE, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE
from cognitive_memory.storage.authorization_issue import build_signed
from cognitive_memory.storage.credential_custody import load_seed
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_registry import load_registry


def _key(purpose: str, anchor_id: str, revision: int) -> Ed25519PrivateKey:
    seed = load_seed(purpose, anchor_id, revision)
    try:
        return Ed25519PrivateKey.from_private_bytes(seed)
    finally:
        del seed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--permit", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--approver-anchor", required=True)
    parser.add_argument("--executor-anchor", required=True)
    parser.add_argument("--approval-id", required=True)
    parser.add_argument("--target-path", required=True)
    parser.add_argument("--expected-diff", type=Path, required=True)
    parser.add_argument("--purpose", default=REHEARSAL_PURPOSE)
    parser.add_argument("--authorizer", default="rehearsal")
    parser.add_argument("--authorized-at", required=True)
    parser.add_argument("--valid-from", required=True)
    parser.add_argument("--valid-until", required=True)
    args = parser.parse_args(argv)
    if args.purpose == PRODUCTION_PURPOSE or args.registry.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_key_not_created", committed=False)
    registry = load_registry(args.registry)
    if registry["governance_mode"] not in {"Personal", "Team", "Enterprise"}:
        raise IsolatedMigrationError("governance_mode_invalid", committed=False)
    permit = json.loads(args.permit.read_text(encoding="utf-8"))
    approver = _key(args.purpose, args.approver_anchor, 1)
    executor = _key(args.purpose, args.executor_anchor, 1)
    operation, execution = build_signed(
        permit,
        approval_id=args.approval_id,
        approver_id=args.approver_anchor,
        executor_id=args.executor_anchor,
        approver_key=approver,
        executor_key=executor,
        expected_diff=json.loads(args.expected_diff.read_text(encoding="utf-8")),
        target_path=args.target_path,
        meta={
            "authorizer": args.authorizer,
            "authorized_at": args.authorized_at,
            "valid_from": args.valid_from,
            "valid_until": args.valid_until,
        },
    )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "operation-approval.json").write_text(json.dumps(operation), encoding="utf-8")
    (args.out_dir / "execution-permit.json").write_text(json.dumps(execution), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
