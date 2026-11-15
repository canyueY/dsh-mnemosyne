# -*- coding: utf-8 -*-
"""Trust activation on temporary files. No production key and no production registry."""
from __future__ import annotations

import ctypes
import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.admitted_037 import APPLY_DIFF, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE
from cognitive_memory.storage.authorization_issue import build_signed
from cognitive_memory.storage.credential_custody import (
    _read_blob,
    _write_blob,
    delete_seed,
    load_seed,
    read_custody,
    store_seed,
    verify_custody,
    write_custody,
)
from cognitive_memory.storage.governed_037 import execute_governed_037
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_activation import failure_disposition, inspect_registry, production_key_plan
from cognitive_memory.storage.trust_registry import (
    assert_clock,
    load_registry,
    publish_registry,
    register_anchor,
    rotate_anchor,
    save_registry,
    set_lifecycle,
)
import cognitive_memory.storage.credential_custody as custody
import cognitive_memory.storage.trust_registry as registry_mod
from test_cbcc_m2a711_trust import _anchor, _documents
from test_cbcc_m2a762_production import HEAD, _freeze_backup, _now, _permit, _seed

SERVICE = Path(__file__).resolve().parents[2]


def _script(name: str):
    path = SERVICE / "scripts" / name
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ActivationTests(unittest.TestCase):
    def test_plan_does_not_create_production_material(self) -> None:
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        plan = _script("plan_037_production_keys.py")
        self.assertEqual(plan.main([]), 0)
        self.assertIn("public keys", " ".join(production_key_plan()))
        with self.assertRaises(IsolatedMigrationError) as caught:
            plan.main(["--confirm-production-keys"])
        self.assertEqual(str(caught.exception), "production_key_not_created")
        self.assertEqual(failure_disposition(str(caught.exception)), "deny")
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())

    def test_registry_write_refuses_the_production_path_and_private_keys(self) -> None:
        tool = _script("register_037_trust.py")
        self.assertEqual(tool.main([]), 0)
        with self.assertRaises(IsolatedMigrationError) as refused:
            tool.main(["--write", "--registry", str(PRODUCTION_TRUST_REGISTRY), "--public-record", "unused.json"])
        self.assertEqual(str(refused.exception), "production_registry_not_confirmed")
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            record = _anchor("approver", Ed25519PrivateKey.generate(), "operation_approver")
            record["seed"] = "not-a-real-seed"
            body = base / "public.json"
            body.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(IsolatedMigrationError) as private:
                tool.main(["--write", "--registry", str(base / "registry.json"), "--public-record", str(body)])
            self.assertEqual(str(private.exception), "private_key_not_accepted")
            self.assertFalse((base / "registry.json").exists())

    def test_lifecycle_fingerprint_and_file_failures(self) -> None:
        approver = Ed25519PrivateKey.generate()
        executor = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            registry = base / "registry.json"
            os.environ["MNEMOSYNE_TRUST_BYPASS"] = "1"
            try:
                register_anchor(registry, _anchor("approver", approver, "operation_approver"), mode="Personal")
                register_anchor(registry, _anchor("executor", executor, "execution_permit"), mode="Personal")
                report = inspect_registry(registry)
            finally:
                os.environ.pop("MNEMOSYNE_TRUST_BYPASS", None)
            self.assertEqual({item["role"] for item in report["anchors"]}, {"operation_approver", "execution_permit"})
            self.assertEqual(len({item["fingerprint"] for item in report["anchors"]}), 2)
            with self.assertRaises(IsolatedMigrationError) as same:
                register_anchor(registry, _anchor("other", approver, "execution_permit"), mode="Personal")
            self.assertEqual(str(same.exception), "key_role_conflict")
            with self.assertRaises(IsolatedMigrationError) as duplicate:
                register_anchor(registry, _anchor("approver", Ed25519PrivateKey.generate(), "operation_approver"), mode="Personal")
            self.assertEqual(str(duplicate.exception), "anchor_already_registered")
            broken = _anchor("third", Ed25519PrivateKey.generate(), "operation_approver")
            broken["fingerprint"] = "a" * 64
            with self.assertRaises(IsolatedMigrationError) as mismatch:
                register_anchor(base / "other.json", broken, mode="Personal")
            self.assertEqual(str(mismatch.exception), "fingerprint_mismatch")
            broken["public_key"] = "%%%%"
            with self.assertRaises(IsolatedMigrationError) as malformed:
                register_anchor(base / "bad-key.json", broken, mode="Personal")
            self.assertEqual(str(malformed.exception), "public_key_malformed")
            original = registry.read_bytes()
            original_seal = Path(str(registry) + ".seal").read_text(encoding="ascii")
            registry.write_bytes(b"not json")
            with self.assertRaises(IsolatedMigrationError) as replaced:
                load_registry(registry)
            self.assertEqual(str(replaced.exception), "registry_replaced")
            registry.write_bytes(b"{")
            (Path(str(registry) + ".seal")).write_text(hashlib.sha256(b"{").hexdigest(), encoding="ascii")
            with self.assertRaises(IsolatedMigrationError) as damaged:
                load_registry(registry)
            self.assertEqual(str(damaged.exception), "trust_anchor_malformed")
            registry.write_bytes(original)
            Path(str(registry) + ".seal").write_text(original_seal, encoding="ascii")
            loaded = load_registry(registry)
            assert_clock(loaded, _stamp_now())
            with self.assertRaises(IsolatedMigrationError) as clock:
                assert_clock(loaded, _stamp_now() - timedelta(days=2))
            self.assertEqual(str(clock.exception), "trust_clock_rejected")
            snapshot = registry.read_bytes()
            seal = Path(str(registry) + ".seal").read_text(encoding="ascii")
            set_lifecycle(registry, "approver", 1, "SUSPENDED")
            set_lifecycle(registry, "approver", 1, "ACTIVE")
            set_lifecycle(registry, "approver", 1, "REVOKED")
            with self.assertRaises(IsolatedMigrationError) as restored:
                set_lifecycle(registry, "approver", 1, "ACTIVE")
            self.assertEqual(str(restored.exception), "revoked_anchor_not_restored")
            registry.write_bytes(snapshot)
            Path(str(registry) + ".seal").write_text(seal, encoding="ascii")
            with self.assertRaises(IsolatedMigrationError) as rolled:
                load_registry(registry)
            self.assertEqual(str(rolled.exception), "registry_rolled_back")
            self.assertEqual(registry.read_bytes(), snapshot)

    def test_failed_write_keeps_the_previous_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry = Path(tmp) / "registry.json"
            register_anchor(registry, _anchor("approver", Ed25519PrivateKey.generate(), "operation_approver"), mode="Personal")
            before = registry.read_bytes()
            original = registry_mod.publish_registry

            def fail(temporary: Path, destination: Path) -> None:
                raise OSError("full")

            registry_mod.publish_registry = fail
            try:
                with self.assertRaises(IsolatedMigrationError) as failed:
                    set_lifecycle(registry, "approver", 1, "SUSPENDED")
            finally:
                registry_mod.publish_registry = original
            self.assertEqual(str(failed.exception), "registry_write_failed")
            self.assertEqual(registry.read_bytes(), before)
            self.assertEqual(load_registry(registry)["anchors"][0]["lifecycle"], "ACTIVE")
            self.assertIs(registry_mod.publish_registry, publish_registry)

    def test_rotation_rejects_the_old_signature_and_accepts_the_new_one(self) -> None:
        approver = Ed25519PrivateKey.generate()
        replacement = Ed25519PrivateKey.generate()
        executor = Ed25519PrivateKey.generate()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            registry = base / "registry.json"
            _seed(db, rows=2)
            _freeze_backup(db, backup)
            register_anchor(registry, _anchor("approver", approver, "operation_approver"), mode="Personal")
            register_anchor(registry, _anchor("executor", executor, "execution_permit"), mode="Personal")
            permit, operation, execution = _documents(db, backup, approver, executor)
            rotate_anchor(registry, "approver", _anchor("approver", replacement, "operation_approver"))
            with self.assertRaises(IsolatedMigrationError) as old:
                execute_governed_037(
                    db, operation, execution, registry_path=registry, observed_commit=HEAD,
                    audit_path=base / "old.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(old.exception), "anchor_revision_mismatch")
            self.assertFalse((base / "ledger.db").exists())
            fresh, _ignored = _permit(db, backup)
            meta = {"authorizer": "rehearsal", "authorized_at": _now(), "valid_from": _now(-1), "valid_until": _now(2)}
            new_operation, new_execution = build_signed(
                fresh, approval_id="rotated", approver_id="approver", executor_id="executor",
                approver_key=replacement, executor_key=executor, expected_diff=APPLY_DIFF,
                target_path=str(db.resolve()), signer_revision=2, executor_revision=1, meta=meta,
            )
            applied = execute_governed_037(
                db, new_operation, new_execution, registry_path=registry, observed_commit=HEAD,
                audit_path=base / "new.jsonl", ledger_path=base / "ledger.db",
            )
            self.assertEqual(applied["permit_state"], "COMMITTED")

    def test_custody_metadata_can_be_suspended_without_returning_the_seed(self) -> None:
        purpose = REHEARSAL_PURPOSE
        anchor_id = "m2a712-custody"
        seed = os.urandom(32)
        try:
            store_seed(purpose, anchor_id, 1, seed)
            meta = write_custody(purpose, anchor_id, 1, role="operation_approver", created_at=_now())
            self.assertNotIn(seed.hex(), json.dumps(meta))
            checked = verify_custody(purpose, anchor_id, 1)
            self.assertEqual(checked["credential_reference"], f"Mnemosyne037/{purpose}/{anchor_id}/r1")
            self.assertNotIn("seed", checked)
            write_custody(purpose, anchor_id, 1, role="operation_approver", created_at=_now(), lifecycle="SUSPENDED")
            with self.assertRaises(IsolatedMigrationError) as suspended:
                load_seed(purpose, anchor_id, 1)
            self.assertEqual(str(suspended.exception), "credential_suspended")
            write_custody(purpose, anchor_id, 1, role="operation_approver", created_at=_now(), lifecycle="REVOKED")
            with self.assertRaises(IsolatedMigrationError) as revoked:
                write_custody(purpose, anchor_id, 1, role="operation_approver", created_at=_now(), lifecycle="ACTIVE")
            self.assertEqual(str(revoked.exception), "revoked_credential_not_restored")
            _write_blob(
                f"Mnemosyne037/{purpose}/{anchor_id}/r2/meta",
                json.dumps({"revision": 1, "lifecycle": "ACTIVE", "role": "execution_permit", "anchor_id": anchor_id, "purpose": purpose, "credential_reference": "x", "created_at": _now()}).encode(),
                "037 custody metadata",
            )
            with self.assertRaises(IsolatedMigrationError) as mismatch:
                read_custody(purpose, anchor_id, 2)
            self.assertEqual(str(mismatch.exception), "credential_revision_mismatch")
        finally:
            delete_seed(purpose, anchor_id, 1)
            delete_seed(purpose, anchor_id, 2)

    def test_missing_store_and_unavailable_store_deny_new_authorization(self) -> None:
        purpose = REHEARSAL_PURPOSE
        with self.assertRaises(IsolatedMigrationError) as missing:
            load_seed(purpose, "m2a712-missing", 1)
        self.assertEqual(str(missing.exception), "signing_seed_missing")
        self.assertEqual(failure_disposition("signing_seed_missing"), "deny")
        original = custody._credential_error
        custody._credential_error = lambda: 5
        try:
            with self.assertRaises(IsolatedMigrationError) as unavailable:
                _read_blob(f"Mnemosyne037/{purpose}/m2a712-missing/r1")
        finally:
            custody._credential_error = original
        self.assertEqual(str(unavailable.exception), "credential_store_unavailable")
        audit = Path(tempfile.gettempdir()) / "m2a712-audit-remains.jsonl"
        audit.write_text("keep\n", encoding="utf-8")
        self.assertTrue(audit.exists())
        audit.unlink()


def _stamp_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc)
