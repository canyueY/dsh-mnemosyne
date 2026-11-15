# -*- coding: utf-8 -*-
"""Provisioning state machine. Production keys and the production registry stay closed."""
from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
import uuid
from pathlib import Path

from cognitive_memory.storage.admitted_037 import PRODUCTION_PURPOSE, PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.credential_custody import load_seed
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.provisioning import (
    activate,
    apply_registry,
    export_session_public,
    forget_rehearsal,
    generate_rehearsal_keys,
    load_session,
    new_session,
    prepare_registry,
    preview_registry,
    reconcile,
    resume_suspended,
    revoke_session,
    accept_current_signer,
    rotate_role,
    seed_from_key,
    store_generated_keys,
    suspend_session,
    transition,
    verify_session,
)
from cognitive_memory.storage import trust_registry
from cognitive_memory.storage.trust_registry import load_registry
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

SERVICE = Path(__file__).resolve().parents[2]


def _tool(name: str):
    spec = importlib.util.spec_from_file_location(name, SERVICE / "scripts" / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ids() -> dict[str, str]:
    token = uuid.uuid4().hex[:12]
    return {"operation_approver": f"m2a713-a-{token}", "execution_permit": f"m2a713-p-{token}"}


def _enroll(base: Path, mode: str = "Personal"):
    session = base / "session.json"
    registry = base / "registry.json"
    new_session(session, mode=mode)
    exported, seeds = generate_rehearsal_keys(session, _ids(), confirmed="rehearsal-only")
    store_generated_keys(session, seeds)
    export_session_public(session)
    verify_session(session)
    prepare_registry(session, registry)
    return session, registry, seeds, exported


class ProvisioningTests(unittest.TestCase):
    def test_plan_and_confirm_cannot_create_production_keys(self) -> None:
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        tool = _tool("provision_037_production_keys.py")
        self.assertEqual(tool.main(["plan"]), 0)
        self.assertEqual(tool.main(["plan", "--confirm"]), 2)
        os.environ["MNEMOSYNE_CONFIRM_PRODUCTION"] = "1"
        try:
            with self.assertRaises(IsolatedMigrationError) as closed:
                new_session(Path("unused-session.json"), purpose=PRODUCTION_PURPOSE)
        finally:
            os.environ.pop("MNEMOSYNE_CONFIRM_PRODUCTION", None)
        self.assertEqual(str(closed.exception), "production_key_not_created")
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())

    def test_full_rehearsal_enrollment_is_one_pair(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session, registry, seeds, exported = _enroll(base)
            try:
                self.assertNotEqual(
                    exported["operation_approver"]["fingerprint"],
                    exported["execution_permit"]["fingerprint"],
                )
                preview = preview_registry(session)
                self.assertFalse(preview["exists"])
                self.assertEqual(len(preview["anchors"]), 2)
                registered = apply_registry(session, confirmed="rehearsal-only")
                self.assertEqual(registered["state"], "REGISTERED")
                self.assertEqual(len(load_registry(registry)["anchors"]), 2)
                self.assertEqual(reconcile(session)["state"], "REGISTERED")
                self.assertEqual(activate(session)["state"], "ACTIVE")
                text = session.read_text(encoding="utf-8")
                self.assertNotIn(seeds["operation_approver"].hex(), text)
                self.assertNotIn("private_key", text)
                self.assertIn(trust_registry.LAST_DIRECTORY_SYNC, {"file_fsync_only", "directory_fsync"})
                with self.assertRaises(IsolatedMigrationError) as duplicate:
                    apply_registry(session, confirmed="rehearsal-only")
                self.assertEqual(str(duplicate.exception), "duplicate_enrollment")
            finally:
                forget_rehearsal(session)

    def test_incomplete_and_failed_writes_require_reconcile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session = base / "session.json"
            new_session(session)
            ids = _ids()
            _exported, seeds = generate_rehearsal_keys(session, ids, confirmed="rehearsal-only")
            with self.assertRaises(IsolatedMigrationError):
                store_generated_keys(session, seeds, fail_second_seed=True)
            self.assertEqual(load_session(session)["state"], "RECONCILE_REQUIRED")
            self.assertEqual(len(load_seed("mnemosyne_037_rehearsal", ids["operation_approver"], 1)), 32)
            with self.assertRaises(IsolatedMigrationError):
                load_seed("mnemosyne_037_rehearsal", ids["execution_permit"], 1)
            forget_rehearsal(session)
            with self.assertRaises(IsolatedMigrationError) as skipped:
                transition("PLANNED", "ACTIVE")
            self.assertEqual(str(skipped.exception), "provisioning_skip_forbidden")

    def test_metadata_failure_and_registry_failure_do_not_delete_the_first_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session = base / "session.json"
            new_session(session)
            ids = _ids()
            _exported, seeds = generate_rehearsal_keys(session, ids, confirmed="rehearsal-only")
            with self.assertRaises(IsolatedMigrationError) as failed:
                store_generated_keys(session, seeds, fail_first_meta=True)
            self.assertEqual(str(failed.exception), "credential_store_unavailable")
            self.assertEqual(load_session(session)["state"], "RECONCILE_REQUIRED")
            self.assertNotEqual(load_session(session)["state"], "ACTIVE")
            forget_rehearsal(session)

    def test_restart_reconciles_without_rewriting_the_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session, registry, _seeds, _exported = _enroll(base)
            try:
                apply_registry(session, confirmed="rehearsal-only")
                original = registry.read_bytes()
                saved = load_session(session)
                saved["state"] = "USER_APPROVAL_PENDING"
                session.write_text(json.dumps(saved), encoding="utf-8")
                self.assertEqual(reconcile(session)["state"], "REGISTERED")
                self.assertEqual(registry.read_bytes(), original)
                load_seed("mnemosyne_037_rehearsal", saved["roles"]["operation_approver"]["anchor_id"], 1)
                from cognitive_memory.storage.credential_custody import delete_seed
                delete_seed("mnemosyne_037_rehearsal", saved["roles"]["execution_permit"]["anchor_id"], 1)
                self.assertEqual(reconcile(session)["state"], "RECONCILE_REQUIRED")
            finally:
                forget_rehearsal(session)

    def test_revoke_and_rotation_keep_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session, registry, _seeds, exported = _enroll(base)
            try:
                apply_registry(session, confirmed="rehearsal-only")
                activate(session)
                old = exported["operation_approver"]["fingerprint"]
                key = Ed25519PrivateKey.generate()
                seed = seed_from_key(key)
                del key
                try:
                    rotated = rotate_role(session, "operation_approver", seed)
                finally:
                    del seed
                self.assertNotEqual(rotated["fingerprint"], old)
                self.assertEqual(rotated["revision"], 2)
                loaded = load_registry(registry)
                old_rows = [item for item in loaded["anchors"] if item["fingerprint"] == old]
                self.assertEqual(old_rows[0]["lifecycle"], "REVOKED")
                with self.assertRaises(IsolatedMigrationError) as old_signature:
                    accept_current_signer(registry, old)
                self.assertEqual(str(old_signature.exception), "trust_anchor_revoked")
                self.assertGreaterEqual(len(load_session(session)["history"]), 2)
                suspend_session(session)
                self.assertEqual(load_session(session)["state"], "SUSPENDED")
                resume_suspended(session)
                revoke_session(session)
                with self.assertRaises(IsolatedMigrationError) as blocked:
                    resume_suspended(session)
                self.assertEqual(str(blocked.exception), "provisioning_skip_forbidden")
            finally:
                forget_rehearsal(session)

    def test_enterprise_is_not_lowered_by_the_environment(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            session = Path(tmp) / "session.json"
            new_session(session, mode="Enterprise")
            os.environ["MNEMOSYNE_GOVERNANCE_MODE"] = "Personal"
            try:
                with self.assertRaises(IsolatedMigrationError) as blocked:
                    generate_rehearsal_keys(session, _ids(), confirmed="rehearsal-only")
            finally:
                os.environ.pop("MNEMOSYNE_GOVERNANCE_MODE", None)
            self.assertEqual(str(blocked.exception), "enterprise_requires_distinct_custodian")
            self.assertEqual(load_session(session)["state"], "PLANNED")
            self.assertEqual(load_session(session)["governance_mode"], "Enterprise")

    def test_registry_commands_stay_read_only_until_rehearsal_apply(self) -> None:
        tool = _tool("register_037_trust.py")
        self.assertEqual(tool.main(["plan"]), 0)
        self.assertEqual(tool.main(["plan", "--confirm"]), 2)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            session, registry, _seeds, _exported = _enroll(base)
            try:
                before = session.read_bytes()
                self.assertEqual(tool.main(["preview", "--session", str(session)]), 0)
                self.assertEqual(session.read_bytes(), before)
                self.assertFalse(registry.exists())
                self.assertEqual(tool.main(["apply", "--session", str(session), "--confirm-rehearsal", "rehearsal-only"]), 0)
                self.assertTrue(registry.is_file())
                with self.assertRaises(IsolatedMigrationError):
                    tool.main(["apply", "--session", str(session), "--registry", str(PRODUCTION_TRUST_REGISTRY), "--confirm-rehearsal", "rehearsal-only"])
                self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
            finally:
                forget_rehearsal(session)
