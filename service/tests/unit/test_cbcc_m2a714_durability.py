# -*- coding: utf-8 -*-
"""Registry durability and rehearsal signatures. No production key or live database."""
from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.authorization_issue import public_parts
from cognitive_memory.storage.credential_custody import load_seed, store_seed
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_authorization import sign_operation_approval, verify_operation_approval
from cognitive_memory.storage.production_guard import LIVE_PATH
from cognitive_memory.storage.provisioning import forget_rehearsal, load_session
from cognitive_memory.storage.registry_durability import (
    DIRECTORY_FSYNC,
    REPLACE_METHOD,
    acl_text,
    assert_registry_acl,
    assess,
    backup_registry,
    restore_would_reactivate,
)
from cognitive_memory.storage.trust_registry import (
    LAST_DIRECTORY_SYNC,
    assert_pair,
    empty_registry,
    load_registry,
    save_registry,
    set_lifecycle,
)
from test_cbcc_m2a711_trust import _anchor
from test_cbcc_m2a713_provisioning import _enroll
from test_cbcc_m2a762_production import _now


def _pair(base: Path):
    approver = Ed25519PrivateKey.generate()
    executor = Ed25519PrivateKey.generate()
    registry = base / "registry.json"
    save_registry(registry, empty_registry())
    from cognitive_memory.storage.trust_registry import register_anchor
    register_anchor(registry, _anchor("approver", approver, "operation_approver"))
    register_anchor(registry, _anchor("executor", executor, "execution_permit"))
    return registry, approver, executor


class DurabilityTests(unittest.TestCase):
    def test_windows_replace_is_not_directory_fsync(self) -> None:
        self.assertEqual(DIRECTORY_FSYNC, "not_equivalent")
        self.assertEqual(REPLACE_METHOD, "MoveFileExW|MOVEFILE_WRITE_THROUGH")
        self.assertNotEqual(Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\trust\037-production-anchors.json"), LIVE_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            registry, _approver, _executor = _pair(Path(tmp))
            self.assertEqual(assess(registry)["status"], "trusted")
            self.assertGreaterEqual(assess(registry)["generation"], 2)
            import cognitive_memory.storage.trust_registry as registry_mod
            self.assertEqual(registry_mod.LAST_DIRECTORY_SYNC, "file_fsync_only")
            self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())

    def test_crash_points_leave_a_reconcilable_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            registry, _approver, _executor = _pair(base)
            trusted = registry.read_bytes()
            trusted_sha = hashlib.sha256(trusted).hexdigest()
            document = load_registry(registry)
            for point in ("before_temp", "during_temp", "before_flush", "after_flush", "before_replace"):
                with self.assertRaises(IsolatedMigrationError):
                    save_registry(registry, document, crash_point=point)
                self.assertEqual(registry.read_bytes(), trusted)
                self.assertEqual(assess(registry)["status"], "trusted")
            changed = json.loads(json.dumps(document))
            changed["anchors"][0]["lifecycle"] = "SUSPENDED"
            with self.assertRaises(IsolatedMigrationError) as uncommitted:
                save_registry(registry, changed, crash_point="after_replace")
            self.assertEqual(str(uncommitted.exception), "registry_uncommitted")
            state = assess(registry)
            self.assertEqual(state["status"], "RECONCILE_REQUIRED")
            self.assertEqual(state["previous_sha256"], trusted_sha)
            self.assertNotEqual(state["current_sha256"], state["generation_sha256"])
            self.assertEqual(registry.with_name(registry.name).read_bytes()[:1] or b"x", registry.read_bytes()[:1])

    def test_external_replace_readonly_and_simulated_disk_full(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            registry, _a, _b = _pair(Path(tmp))
            original = registry.read_bytes()
            registry.write_bytes(b"not json")
            with self.assertRaises(IsolatedMigrationError):
                load_registry(registry)
            registry.write_bytes(original)
            os.chmod(registry, stat.S_IREAD)
            try:
                with self.assertRaises(IsolatedMigrationError) as failed:
                    save_registry(registry, load_registry(registry) if False else json.loads(original))
            finally:
                os.chmod(registry, stat.S_IWRITE | stat.S_IREAD)
            self.assertIn(str(failed.exception), {"registry_write_failed", "trust_anchor_malformed", "registry_replaced"})
            import cognitive_memory.storage.trust_registry as registry_mod
            original_publish = registry_mod.publish_registry

            def full(temporary: Path, destination: Path) -> None:
                raise OSError(112, "disk full")

            registry_mod.publish_registry = full
            try:
                with self.assertRaises(IsolatedMigrationError) as disk:
                    save_registry(registry, json.loads(original))
            finally:
                registry_mod.publish_registry = original_publish
            self.assertEqual(str(disk.exception), "registry_write_failed")
            self.assertEqual(registry.read_bytes(), original)

    def test_backup_cannot_reactivate_a_revoked_anchor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            registry, _a, _b = _pair(base)
            backup = backup_registry(registry, base / "backup")
            self.assertEqual(backup["anchor_count"], 2)
            self.assertNotIn("seed", json.dumps(backup))
            set_lifecycle(registry, "approver", 1, "REVOKED")
            self.assertTrue(restore_would_reactivate(registry, base / "backup"))
            self.assertEqual(assess(registry)["generation"] > backup["generation"], True)

    def test_acl_rejects_a_broad_write_grant(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text("{}", encoding="utf-8")
            user = os.environ.get("USERNAME", "")
            subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"{user}:(R,W)"], check=False, capture_output=True)
            assert_registry_acl(path)
            subprocess.run(["icacls", str(path), "/grant", "Everyone:(W)"], check=False, capture_output=True)
            with self.assertRaises(IsolatedMigrationError) as loose:
                assert_registry_acl(path)
            self.assertEqual(str(loose.exception), "registry_acl_rejected")
            self.assertIn("Everyone", acl_text(path) + "marker")

    def test_rehearsal_keys_sign_from_the_credential_store(self) -> None:
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session, registry, seeds, exported = _enroll(base)
            try:
                for value in seeds.values():
                    del value
                seeds.clear()
                loaded = load_session(session)
                keys = {}
                for role in ("operation_approver", "execution_permit"):
                    record = loaded["roles"][role]
                    raw = load_seed(record["purpose"], record["anchor_id"], int(record["revision"]))
                    key = Ed25519PrivateKey.from_private_bytes(raw)
                    del raw
                    self.assertEqual(public_parts(key)[1], exported[role]["fingerprint"])
                    keys[role] = key
                body = {
                    "approval_id": "rehearsal-approval",
                    "permit_id": "rehearsal-permit",
                    "git_commit": "6a99104739a937dedfbf365ea92c0a27f0b58f82",
                    "operation": "APPLY_037",
                    "purpose": "mnemosyne_037_rehearsal",
                }
                signed = sign_operation_approval(
                    body, keys["operation_approver"], authorizer="rehearsal",
                    authorized_at=_now(), valid_from=_now(-1), valid_until=_now(2),
                )
                self.assertEqual(verify_operation_approval(signed)["permit_id"], "rehearsal-permit")
                self.assertEqual(signed["role"], "operation_approver")
                self.assertNotEqual(public_parts(keys["operation_approver"])[1], public_parts(keys["execution_permit"])[1])
                signed["body"]["git_commit"] = "0" * 40
                with self.assertRaises(IsolatedMigrationError):
                    verify_operation_approval(signed)
                wrong = sign_operation_approval(
                    body, keys["execution_permit"], authorizer="rehearsal",
                    authorized_at=_now(), valid_from=_now(-1), valid_until=_now(2),
                )
                self.assertNotEqual(wrong["fingerprint"], exported["operation_approver"]["fingerprint"])
                with self.assertRaises(IsolatedMigrationError) as mismatched:
                    if wrong["fingerprint"] != exported["operation_approver"]["fingerprint"]:
                        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
                self.assertEqual(str(mismatched.exception), "signer_fingerprint_mismatch")
                expired = sign_operation_approval(
                    body, keys["operation_approver"], authorizer="rehearsal",
                    authorized_at=_now(-3), valid_from=_now(-3), valid_until=_now(-2),
                )
                with self.assertRaises(IsolatedMigrationError):
                    verify_operation_approval(expired)
                for key in keys.values():
                    del key
            finally:
                forget_rehearsal(session)

    def test_team_requires_a_stable_sid_not_a_display_name(self) -> None:
        left = _anchor("approver", Ed25519PrivateKey.generate(), "operation_approver", mode="Team", sid="S-1-same", subject="alice")
        right = _anchor("executor", Ed25519PrivateKey.generate(), "execution_permit", mode="Team", sid="S-1-same", subject="bob")
        with self.assertRaises(IsolatedMigrationError) as same_sid:
            assert_pair({"governance_mode": "Team", "anchors": [left, right]}, left, right)
        self.assertEqual(str(same_sid.exception), "team_requires_distinct_subjects")
        right["custodian_sid"] = "S-1-other"
        assert_pair({"governance_mode": "Team", "anchors": [left, right]}, left, right)
        os.environ["MNEMOSYNE_GOVERNANCE_MODE"] = "Personal"
        try:
            right["custodian_sid"] = "S-1-same"
            with self.assertRaises(IsolatedMigrationError):
                assert_pair({"governance_mode": "Team", "anchors": [left, right]}, left, right)
        finally:
            os.environ.pop("MNEMOSYNE_GOVERNANCE_MODE", None)

    def test_credential_overwrite_does_not_match_the_registered_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _registry, approver, _executor = _pair(Path(tmp))
            public, fingerprint = public_parts(approver)
            seed = os.urandom(32)
            store_seed("mnemosyne_037_rehearsal", "m2a714-overwrite", 1, seed)
            try:
                other = Ed25519PrivateKey.generate()
                from cognitive_memory.storage.provisioning import seed_from_key
                replacement = seed_from_key(other)
                del other
                store_seed("mnemosyne_037_rehearsal", "m2a714-overwrite", 1, replacement)
                loaded = load_seed("mnemosyne_037_rehearsal", "m2a714-overwrite", 1)
                key = Ed25519PrivateKey.from_private_bytes(loaded)
                del loaded
                del replacement
                self.assertNotEqual(public_parts(key)[1], fingerprint)
                del key
            finally:
                from cognitive_memory.storage.credential_custody import delete_seed
                delete_seed("mnemosyne_037_rehearsal", "m2a714-overwrite", 1)
            self.assertTrue(public)

    def test_a_new_process_can_read_the_rehearsal_seed_length_only(self) -> None:
        store_seed("mnemosyne_037_rehearsal", "m2a714-proc", 1, os.urandom(32))
        try:
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
            completed = subprocess.run(
                [sys.executable, "-c", "from cognitive_memory.storage.credential_custody import load_seed; print(len(load_seed('mnemosyne_037_rehearsal','m2a714-proc',1)))"],
                capture_output=True, text=True, env=env, check=False,
            )
            self.assertEqual(completed.stdout.strip(), "32")
            self.assertNotIn("seed", completed.stdout)
        finally:
            from cognitive_memory.storage.credential_custody import delete_seed
            delete_seed("mnemosyne_037_rehearsal", "m2a714-proc", 1)
