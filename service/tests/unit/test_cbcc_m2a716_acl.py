# -*- coding: utf-8 -*-
"""Trust-store ACL policy. No production directory is created or modified."""
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_registry import empty_registry, save_registry
from cognitive_memory.storage.trust_storage_acl import (
    assert_tree,
    create_controlled_root,
    current_user_sid,
    grant_sid,
    lock_tree,
    lookup_account_sid,
    offending_ace,
    prepare_trust_tree,
    read_security,
    review_parent,
)


class AclPolicyTests(unittest.TestCase):
    def test_controlled_tree_rejects_foreign_and_unknown_write_aces(self) -> None:
        user = current_user_sid()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "trust-root"
            allow = prepare_trust_tree(root)
            self.assertEqual(allow, (user,))
            assert_tree(root, set(allow))
            outside = review_parent(root, set(allow))
            self.assertFalse(outside["protected"])
            registry = root / "trust" / "registry.json"
            save_registry(registry, empty_registry())
            lock_tree(root, allow)
            security = read_security(registry)
            self.assertEqual({ace["sid"] for ace in security["aces"]}, {user})
            self.assertEqual(security["aces"][0]["mask"] & _WRITE_DAC, 0)
            for sid, mask in (
                ("S-1-1-0", 0x00000002),
                ("S-1-5-32-545", 0x00000002),
                ("S-1-5-11", 0x00000002),
                ("S-1-5-21-9-9-9-999", 0x00000002),
            ):
                grant_sid(registry, sid, mask)
                with self.assertRaises(IsolatedMigrationError) as rejected:
                    read_and_assert(registry, set(allow))
                self.assertEqual(str(rejected.exception), "trust_acl_rejected")
                lock_tree(root, allow)
            grant_sid(root / "trust", "S-1-5-21-9-9-9-998", 0x00000040)
            with self.assertRaises(IsolatedMigrationError):
                read_and_assert(root / "trust", set(allow))
            sandbox = lookup_account_sid("CodexSandboxUsers")
            self.assertNotEqual(sandbox, user)
            grant_sid(registry, sandbox, 0x00000002)
            with self.assertRaises(IsolatedMigrationError) as sandbox_rejected:
                read_and_assert(registry, set(allow))
            self.assertEqual(str(sandbox_rejected.exception), "trust_acl_rejected")

    def test_inherited_loose_ace_and_backup_directory_fail_closed(self) -> None:
        user = current_user_sid()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            parent = base / "loose"
            parent.mkdir()
            subprocess.run(["icacls", str(parent), "/grant", "*S-1-1-0:(OI)(CI)(W)"], check=True, capture_output=True)
            child = parent / "registry.json"
            child.write_text("{}", encoding="utf-8")
            with self.assertRaises(IsolatedMigrationError) as inherited:
                read_and_assert(child, {user})
            self.assertEqual(str(inherited.exception), "trust_acl_rejected")
            root = base / "controlled"
            allow = create_controlled_root(root)
            loose_backup = base / "backup"
            loose_backup.mkdir()
            (loose_backup / "registry.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(IsolatedMigrationError):
                assert_tree(loose_backup, set(allow))
            lock_tree(loose_backup, allow)
            assert_tree(loose_backup, set(allow))

    def test_acl_failures_do_not_pass(self) -> None:
        import cognitive_memory.storage.trust_storage_acl as acl
        user = current_user_sid()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registry.json"
            path.write_text("{}", encoding="utf-8")
            original_read = acl.read_security
            original_set = acl._set_protected_dacl
            acl.read_security = lambda _path: (_ for _ in ()).throw(IsolatedMigrationError("trust_acl_unreadable", committed=False))
            try:
                with self.assertRaises(IsolatedMigrationError) as unreadable:
                    acl.assert_trust_acl(path, {user})
            finally:
                acl.read_security = original_read
            self.assertEqual(str(unreadable.exception), "trust_acl_unreadable")
            acl.read_security = lambda _path: {"owner": "S-1-5-21-9-9-9-1", "aces": [{"type": 0, "flags": 0, "mask": 0x120089, "sid": user, "inherited": False}]}
            try:
                with self.assertRaises(IsolatedMigrationError) as owner:
                    acl.assert_trust_acl(path, {user})
            finally:
                acl.read_security = original_read
            self.assertEqual(str(owner.exception), "trust_acl_owner_rejected")
            acl._set_protected_dacl = lambda *_args, **_kwargs: (_ for _ in ()).throw(IsolatedMigrationError("trust_acl_apply_failed", committed=False))
            try:
                with self.assertRaises(IsolatedMigrationError) as failed:
                    acl.lock_path(path, (user,))
            finally:
                acl._set_protected_dacl = original_set
            self.assertEqual(str(failed.exception), "trust_acl_apply_failed")
        self.assertEqual(offending_ace({"type": 0, "flags": 0, "mask": 0x2, "sid": "S-1-1-0"}, {user}), "foreign_write:S-1-1-0")
        source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage" / "admitted_037.py"
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), "a3f0589ec3ad34748741a0f8eba196b5c2ce77848d89802bf444f03a7cb38b97")
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())


_WRITE_DAC = 0x00040000


def read_and_assert(path: Path, allow: set[str]) -> None:
    from cognitive_memory.storage.trust_storage_acl import assert_trust_acl
    assert_trust_acl(path, allow)
