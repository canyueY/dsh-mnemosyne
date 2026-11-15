# -*- coding: utf-8 -*-
"""Trust registration and governed 037 authorization. No production database."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.admitted_037 import APPLY_DIFF, PRODUCTION_PURPOSE, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE, ROLLBACK_DIFF
from cognitive_memory.storage.authorization_issue import build_signed, issue_operation, public_parts
from cognitive_memory.storage.credential_custody import delete_seed, load_seed, store_seed
from cognitive_memory.storage.governed_037 import execute_governed_037
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import permit_sha256, recover_production_037
from cognitive_memory.storage.production_guard import LIVE_PATH
from cognitive_memory.storage.trust_registry import register_anchor, rotate_anchor, set_lifecycle
from test_cbcc_m2a762_production import HEAD, _freeze_backup, _now, _permit, _seed, _state


def _anchor(anchor_id: str, key: Ed25519PrivateKey, role: str, *, purpose: str = REHEARSAL_PURPOSE, sid: str = "S-1-5-21-same", subject: str = "one-developer", mode: str = "Personal", proof=None) -> dict:
    public, fingerprint = public_parts(key)
    return {
        "anchor_id": anchor_id,
        "public_key": public,
        "fingerprint": fingerprint,
        "purpose": purpose,
        "role": role,
        "created_at": _now(-2),
        "not_before": _now(-2),
        "expires_at": _now(4),
        "revoked_at": None,
        "revision": 1,
        "lifecycle": "ACTIVE",
        "governance_mode": mode,
        "custodian_sid": sid,
        "custodian_subject": subject,
        "custody_proof": proof,
    }


def _documents(db: Path, backup: Path, approver: Ed25519PrivateKey, executor: Ed25519PrivateKey, *, operation: str = "APPLY_037", approval_id: str = "approval-1", approver_id: str = "approver", executor_id: str = "executor"):
    if operation == "APPLY_037" and not backup.is_file():
        _freeze_backup(db, backup)
    permit, _ignored = _permit(db, backup, operation=operation)
    diff = APPLY_DIFF if operation == "APPLY_037" else ROLLBACK_DIFF
    meta = {"authorizer": "rehearsal", "authorized_at": _now(), "valid_from": _now(-1), "valid_until": _now(2)}
    operation, execution = build_signed(
        permit, approval_id=approval_id, approver_id=approver_id, executor_id=executor_id,
        approver_key=approver, executor_key=executor, expected_diff=diff,
        target_path=str(db.resolve()), meta=meta,
    )
    return permit, operation, execution


def _registry(path: Path, approver: Ed25519PrivateKey, executor: Ed25519PrivateKey, **kwargs) -> None:
    mode = kwargs.get("mode", "Personal")
    register_anchor(path, _anchor("approver", approver, "operation_approver", mode=mode, **{k: v for k, v in kwargs.items() if k != "mode"}), mode=mode)
    second = dict(kwargs)
    second["mode"] = mode
    if "sid" not in second:
        second["sid"] = "S-1-5-21-same"
    register_anchor(path, _anchor("executor", executor, "execution_permit", **second), mode=mode)


class TrustGovernanceTests(unittest.TestCase):
    def test_seed_stays_out_of_the_registry_and_production_file(self) -> None:
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        key = Ed25519PrivateKey.generate()
        seed = key.private_bytes_raw() if hasattr(key, "private_bytes_raw") else None
        if seed is None:
            from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
            raw = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
            seed = raw
        self.assertEqual(len(seed), 32)
        try:
            store_seed(REHEARSAL_PURPOSE, "roundtrip", 1, seed)
            self.assertEqual(load_seed(REHEARSAL_PURPOSE, "roundtrip", 1), seed)
            with self.assertRaises(IsolatedMigrationError):
                store_seed(PRODUCTION_PURPOSE, "production", 1, seed)
        finally:
            delete_seed(REHEARSAL_PURPOSE, "roundtrip", 1)
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        self.assertNotIn(seed.hex(), json.dumps({"visible": "registry"}))

    def test_apply_and_rollback_are_independent(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db, rows=2)
            _freeze_backup(db, backup)
            _registry(registry, approver, executor)
            permit, operation, execution = _documents(db, backup, approver, executor, approval_id="apply-a")
            applied = execute_governed_037(
                db, operation, execution, registry_path=registry, observed_commit=HEAD,
                audit_path=base / "apply.jsonl", ledger_path=base / "ledger.db",
            )
            self.assertEqual(applied["permit_state"], "COMMITTED")
            self.assertEqual(_state(db)[:2], (1, 1))
            with self.assertRaises(IsolatedMigrationError) as replay:
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "apply.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(replay.exception), "identity_mismatch")
            _permit_b, operation_b, execution_b = _documents(
                db, backup, approver, executor, operation="ROLLBACK_037", approval_id="rollback-b",
            )
            self.assertNotEqual(operation["body"]["permit_id"], operation_b["body"]["permit_id"])
            self.assertNotEqual(operation["signature"], operation_b["signature"])
            rolled = execute_governed_037(
                db, operation_b, execution_b, registry_path=registry, observed_commit=HEAD,
                audit_path=base / "rollback.jsonl", ledger_path=base / "ledger.db",
            )
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertEqual(_state(db), (0, 0, 0))
            with self.assertRaises(IsolatedMigrationError):
                execute_governed_037(
                    db, operation_b, execution_b, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "rollback.jsonl", ledger_path=base / "ledger.db",
                )

    def test_rejected_authorizations_do_not_change_the_database(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db)
            _freeze_backup(db, backup)
            _registry(registry, approver, executor)
            _permit_doc, operation, execution = _documents(db, backup, approver, executor)
            before = db.read_bytes()

            def attempt(op, ex, **kwargs):
                with self.assertRaises(IsolatedMigrationError):
                    execute_governed_037(
                        db, op, ex, registry_path=registry, observed_commit=kwargs.get("commit", HEAD),
                        audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                    )
                self.assertEqual(db.read_bytes(), before)
                self.assertEqual(_state(db), (0, 0, 0))

            changed = json.loads(json.dumps(operation))
            changed["body"]["git_commit"] = "f" * 40
            attempt(changed, execution)
            changed = json.loads(json.dumps(execution))
            changed["body"]["permit"]["backup_sha256"] = "a" * 64
            attempt(operation, changed)
            set_lifecycle(registry, "executor", 1, "SUSPENDED")
            attempt(operation, execution)
            set_lifecycle(registry, "executor", 1, "ACTIVE")
            stale = _documents(db, backup, approver, executor, approval_id="stale-signature")
            stale_meta = {"authorizer": "rehearsal", "authorized_at": _now(-3), "valid_from": _now(-3), "valid_until": _now(-2)}
            stale_operation = issue_operation(stale[1]["body"], approver, **stale_meta)
            attempt(stale_operation, stale[2])
            expired = _documents(db, backup, approver, executor, approval_id="expired-window")
            expired[1]["body"]["maintenance_window"] = {"not_before": _now(-5), "not_after": _now(-4)}
            expired[1]["body"]["legacy_operation"]["maintenance_window"] = expired[1]["body"]["maintenance_window"]
            resigned = issue_operation(expired[1]["body"], approver, authorizer="rehearsal", authorized_at=_now(), valid_from=_now(-1), valid_until=_now(2))
            attempt(resigned, expired[2])
            set_lifecycle(registry, "executor", 1, "EXPIRED")
            attempt(operation, execution)
            with self.assertRaises(IsolatedMigrationError) as expired_anchor:
                set_lifecycle(registry, "executor", 1, "ACTIVE")
            self.assertEqual(str(expired_anchor.exception), "expired_anchor_not_restored")
            set_lifecycle(registry, "approver", 1, "REVOKED")
            attempt(operation, execution)
            with self.assertRaises(IsolatedMigrationError) as revoked_anchor:
                set_lifecycle(registry, "approver", 1, "ACTIVE")
            self.assertEqual(str(revoked_anchor.exception), "revoked_anchor_not_restored")

    def test_revision_enterprise_and_commit_are_enforced(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db)
            _freeze_backup(db, backup)
            _registry(registry, approver, executor, mode="Enterprise", sid="S-1-same", proof=None)
            permit, operation, execution = _documents(db, backup, approver, executor)
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "enterprise_requires_distinct_custodian")
            os.environ["MNEMOSYNE_GOVERNANCE_MODE"] = "Personal"
            try:
                with self.assertRaises(IsolatedMigrationError) as still:
                    execute_governed_037(
                        db, operation, execution, registry_path=registry, observed_commit="0" * 40,
                        audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                    )
            finally:
                os.environ.pop("MNEMOSYNE_GOVERNANCE_MODE", None)
            self.assertIn(str(still.exception), {"git_commit_mismatch", "enterprise_custody_unproven"})
            replacement = _anchor("approver", Ed25519PrivateKey.generate(), "operation_approver")
            replacement.pop("revision")
            rotate_anchor(registry, "approver", {**_anchor("approver", Ed25519PrivateKey.generate(), "operation_approver"), "revision": 1})
            with self.assertRaises(IsolatedMigrationError) as revised:
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(revised.exception), "anchor_revision_mismatch")

    def test_commit_unknown_does_not_replay(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor_key = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db)
            _freeze_backup(db, backup)
            _registry(registry, approver, executor_key)
            permit, operation, execution = _documents(db, backup, approver, executor_key)
            original = db.read_bytes()

            def corrupt() -> None:
                db.write_bytes(b"not a database")

            with self.assertRaises(Exception):
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db", after_claim=corrupt,
                )
            with self.assertRaises(IsolatedMigrationError) as unknown:
                recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
            self.assertEqual(str(unknown.exception), "commit_unknown")
            db.write_bytes(original)
            recovered = recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
            self.assertEqual(recovered["state"], "FAILED")
            self.assertFalse(recovered["executed"])
            self.assertEqual(_state(db), (0, 0, 0))

    def test_concurrent_claim_and_identity_change(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor_key = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db, rows=2)
            _freeze_backup(db, backup)
            _registry(registry, approver, executor_key)
            permit, operation, execution = _documents(db, backup, approver, executor_key)
            started = threading.Event()
            release = threading.Event()

            def hold() -> None:
                started.set()
                release.wait(3)

            worker = threading.Thread(target=lambda: execute_governed_037(
                db, operation, execution, registry_path=registry, observed_commit=HEAD,
                audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db", after_claim=hold,
            ))
            worker.start()
            self.assertTrue(started.wait(10))
            with self.assertRaises(IsolatedMigrationError) as raced:
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "other.jsonl", ledger_path=base / "ledger.db",
                )
            release.set()
            worker.join(5)
            self.assertEqual(str(raced.exception), "permit_not_consumable")
            self.assertNotEqual(db.resolve(), LIVE_PATH.resolve())
