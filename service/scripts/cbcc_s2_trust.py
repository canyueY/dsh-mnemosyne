# -*- coding: utf-8 -*-
"""Trust enrollment and one-role signing. The private key is never a CLI argument."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.bootstrap_bank import BootstrapError
from cognitive_memory.cbcc_trust import (
    abort_permit,
    apply_governed,
    enroll_anchor,
    load_registry,
    reconcile_permit,
    revoke_anchor,
    sign_with_anchor,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CBCC S2 trust and owner controls")
    sub = parser.add_subparsers(dest="command", required=True)
    enroll = sub.add_parser("enroll")
    enroll.add_argument("--registry", required=True)
    enroll.add_argument("--purpose", required=True, choices=("operation_approval", "execution_permit"))
    enroll.add_argument("--role", required=True)
    enroll.add_argument("--valid-from", required=True)
    enroll.add_argument("--valid-until", required=True)
    revoke = sub.add_parser("revoke")
    revoke.add_argument("--registry", required=True)
    revoke.add_argument("--anchor-id", required=True)
    sign = sub.add_parser("sign")
    sign.add_argument("--registry", required=True)
    sign.add_argument("--anchor-id", required=True)
    sign.add_argument("--purpose", required=True, choices=("operation_approval", "execution_permit"))
    sign.add_argument("--payload", required=True)
    sign.add_argument("--out", required=True)
    apply = sub.add_parser("apply")
    apply.add_argument("--database", required=True)
    apply.add_argument("--manifest", required=True)
    apply.add_argument("--approval", required=True)
    apply.add_argument("--permit", required=True)
    apply.add_argument("--registry", required=True)
    apply.add_argument("--backup", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "enroll":
            result = enroll_anchor(
                Path(args.registry),
                purpose=args.purpose,
                scope="disposable",
                valid_from=args.valid_from,
                valid_until=args.valid_until,
                issuer_role=args.role,
            )
        elif args.command == "revoke":
            result = revoke_anchor(Path(args.registry), args.anchor_id)
        elif args.command == "sign":
            payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
            result = sign_with_anchor(Path(args.registry), args.anchor_id, payload, purpose=args.purpose)
            Path(args.out).write_text(json.dumps(result), encoding="utf-8")
            result = {"ok": True, "anchor_id": args.anchor_id, "purpose": args.purpose}
        else:
            result = apply_governed(
                Path(args.database), Path(args.manifest), Path(args.approval), Path(args.permit),
                Path(args.registry), Path(args.backup),
            )
        _ = (load_registry, reconcile_permit, abort_permit)
    except BootstrapError as exc:
        json.dump({"ok": False, "code": exc.code}, sys.stdout)
        sys.stdout.write("\n")
        return 2
    json.dump({key: value for key, value in result.items() if "private" not in key}, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
