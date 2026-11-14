# -*- coding: utf-8 -*-
"""Sign and verify CBCC bootstrap admission. This process never receives a bypass flag."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cognitive_memory.bootstrap_bank import BootstrapError
from cognitive_memory.cbcc_admission import apply_admitted, generate_trust, sign_payload, verify_admission


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CBCC S2 bootstrap admission")
    sub = parser.add_subparsers(dest="command", required=True)
    keygen = sub.add_parser("keygen")
    keygen.add_argument("--public", required=True)
    keygen.add_argument("--secret", required=True)
    keygen.add_argument("--scope", required=True, choices=("disposable", "production"))
    sign = sub.add_parser("sign")
    sign.add_argument("--secret", required=True)
    sign.add_argument("--payload", required=True)
    sign.add_argument("--out", required=True)
    for name in ("verify", "apply"):
        command = sub.add_parser(name)
        command.add_argument("--database", required=True)
        command.add_argument("--manifest", required=True)
        command.add_argument("--approval", required=True)
        command.add_argument("--permit", required=True)
        command.add_argument("--trust-public", required=True)
        command.add_argument("--backup", required=True)
        command.add_argument("--ledger", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "keygen":
            result = generate_trust(Path(args.public), Path(args.secret), scope=args.scope)
        elif args.command == "sign":
            payload = json.loads(Path(args.payload).read_text(encoding="utf-8"))
            result = sign_payload(payload, Path(args.secret))
            Path(args.out).write_text(json.dumps(result), encoding="utf-8")
        elif args.command == "verify":
            result = verify_admission(
                Path(args.database), Path(args.manifest), Path(args.approval), Path(args.permit),
                Path(args.trust_public), Path(args.backup), Path(args.ledger),
            )
        else:
            result = apply_admitted(
                Path(args.database), Path(args.manifest), Path(args.approval), Path(args.permit),
                Path(args.trust_public), Path(args.backup), Path(args.ledger),
            )
    except BootstrapError as exc:
        json.dump({"ok": False, "code": exc.code}, sys.stdout)
        sys.stdout.write("\n")
        return 2
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
