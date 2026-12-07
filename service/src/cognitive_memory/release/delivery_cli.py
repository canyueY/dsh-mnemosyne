"""WP11 operator commands. Production is never an implicit target."""
import argparse
import json
import sqlite3
import subprocess
from pathlib import Path

from cognitive_memory.release import delivery, rollout


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("preflight", "build", "stage", "status", "reconcile", "promote", "rollback", "restore", "export", "record-check", *rollout.ACTIONS))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--restore-to", type=Path)
    parser.add_argument("--check", type=Path)
    parser.add_argument("--tier", choices=("mirror", "canary"))
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--approval-key", type=Path)
    args = parser.parse_args(argv)
    try:
        plan = delivery._read(args.manifest)
        if args.operation in {"preflight", "build", "stage"}:
            result = getattr(delivery, args.operation)(plan)
        elif args.stage is None:
            raise delivery.Gate(40, "stage_required")
        elif args.operation == "record-check":
            if args.check is None or args.tier is None:
                raise delivery.Gate(40, "check_report_and_tier_required")
            result = rollout.record_check(plan, args.stage, args.tier, delivery._read(args.check))
        elif args.operation == "export":
            result = rollout.export(plan, args.stage)
        elif args.operation == "restore":
            if args.restore_to is None:
                raise delivery.Gate(40, "restore_destination_required")
            result = delivery.restore(plan, args.stage, args.restore_to)
        elif args.operation in {"status", "reconcile"}:
            result = getattr(delivery, args.operation)(plan, args.stage)
        else:
            if args.approval is None or args.approval_key is None:
                raise delivery.Gate(20, "signed_approval_required")
            if args.operation in rollout.ACTIONS:
                result = rollout.advance(plan, args.stage, args.operation, args.approval, args.approval_key)
            else:
                result = delivery.switch(plan, args.stage, args.approval, args.approval_key,
                                     rollback=args.operation == "rollback")
    except delivery.Gate as exc:
        print(json.dumps({"phase": args.operation, "status": "refused", "reason": str(exc), "exit_code": exc.code}))
        return exc.code
    except (subprocess.SubprocessError, sqlite3.Error, OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"phase": args.operation, "status": "failed", "reason": type(exc).__name__}))
        return 50
    print(json.dumps(result, ensure_ascii=False))
    return 60 if result.get("phase") == "unknown" else 0


if __name__ == "__main__":
    raise SystemExit(main())
