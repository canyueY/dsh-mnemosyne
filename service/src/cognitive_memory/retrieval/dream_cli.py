"""Explicit local CLI controls for the Rule-only background worker."""
import argparse
import json
import os
from pathlib import Path

from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.retrieval.dream_store import run_dream
from cognitive_memory.storage.db import Database


def add_dream_parser(sub):
    parser = sub.add_parser("dream", help="Run, preview or roll back Rule-only Grounded Dreaming")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--run", action="store_true")
    mode.add_argument("--rollback", metavar="RUN_ID")
    parser.add_argument("--agent-id", required=True)
    parser.add_argument("--agent-token-env", default="MNEMOSYNE_DREAM_AGENT_TOKEN")
    parser.add_argument("--bank", required=True)
    parser.add_argument("--task-context-id", default="")
    parser.set_defaults(func=cmd_dream)


def cmd_dream(args: argparse.Namespace):
    token = os.environ.get(args.agent_token_env, "")
    if not token or not args.dream_explicit_path or (not args.rollback and not args.task_context_id):
        print(json.dumps({"ok": False, "code": "explicit_bank_grant_and_task_required"}))
        return 2
    path = Path(args.data_dir).expanduser().resolve() / "data" / "memory.db"
    if not path.is_file():
        print(json.dumps({"ok": False, "code": "database_missing"}))
        return 2
    db = Database(path)
    try:
        with db.exclusive() as conn:
            migrated = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='dream_runs'"
            ).fetchone()
        if not migrated:
            print(json.dumps({"ok": False, "code": "u2_schema_required"}))
            return 2
        result = run_dream(
            db, agent_id=args.agent_id, token=token, bank=args.bank, task_id=args.task_context_id,
            dry_run=args.dry_run, rollback_id=args.rollback,
        )
    except (AgentAccessError, PermissionError) as exc:
        print(json.dumps({"ok": False, "code": getattr(exc, "code", "grant_denied")}))
        return 2
    finally:
        db.close()
    print(json.dumps({"ok": True, **result}))
    return 0
