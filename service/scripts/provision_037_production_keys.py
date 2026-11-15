# -*- coding: utf-8 -*-
"""Provision rehearsal trust keys. Production generation stays closed."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.provisioning import (
    export_session_public,
    generate_rehearsal_keys,
    load_session,
    new_session,
    reconcile,
    revoke_session,
    rotate_role,
    seed_from_key,
    store_generated_keys,
    suspend_session,
    verify_session,
)


def _print_public(value) -> None:
    print(json.dumps(value, ensure_ascii=False, sort_keys=True))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["plan", "generate", "inspect", "verify", "reconcile", "rotate", "suspend", "revoke"])
    parser.add_argument("--session", type=Path)
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--confirm-rehearsal", default="")
    parser.add_argument("--mode", default="Personal")
    parser.add_argument("--approver-id", default="rehearsal-approver")
    parser.add_argument("--permit-id", default="rehearsal-permit")
    parser.add_argument("--role", default="operation_approver")
    args = parser.parse_args(argv)
    if args.confirm:
        print("production_key_not_created")
        return 2
    if args.command == "plan":
        print("Two Ed25519 keys, operation_approver and execution_permit.")
        print("Production generation is closed. Rehearsal requires --confirm-rehearsal rehearsal-only.")
        print("Private keys stay in the Windows user credential store and are not printed.")
        return 0
    if args.session is None:
        raise IsolatedMigrationError("provisioning_state_invalid", committed=False)
    if args.command == "generate":
        new_session(args.session, mode=args.mode)
        exported, seeds = generate_rehearsal_keys(
            args.session,
            {"operation_approver": args.approver_id, "execution_permit": args.permit_id},
            confirmed=args.confirm_rehearsal,
        )
        try:
            store_generated_keys(args.session, seeds)
            export_session_public(args.session)
            verified = verify_session(args.session)
        finally:
            seeds.clear()
        _print_public({role: exported[role]["fingerprint"] for role in exported})
        _print_public({"state": verified["state"]})
        return 0
    session = load_session(args.session)
    if args.command == "inspect":
        public = {}
        for role, record in session.get("roles", {}).items():
            public[role] = {key: record[key] for key in ("anchor_id", "fingerprint", "role", "revision", "lifecycle")}
        _print_public({"state": session["state"], "roles": public})
        return 0
    if args.command == "verify":
        if session["state"] == "PUBLIC_KEY_EXPORTED":
            _print_public({"state": verify_session(args.session)["state"]})
        else:
            _print_public({"state": reconcile(args.session)["state"]})
        return 0
    if args.command == "reconcile":
        _print_public({"state": reconcile(args.session)["state"]})
        return 0
    if args.command == "suspend":
        _print_public({"state": suspend_session(args.session)["state"]})
        return 0
    if args.command == "revoke":
        _print_public({"state": revoke_session(args.session)["state"]})
        return 0
    key = Ed25519PrivateKey.generate()
    seed = seed_from_key(key)
    del key
    try:
        exported = rotate_role(args.session, args.role, seed)
    finally:
        del seed
    _print_public({"fingerprint": exported["fingerprint"], "revision": exported["revision"]})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except IsolatedMigrationError as exc:
        print(str(exc))
        sys.exit(2)
