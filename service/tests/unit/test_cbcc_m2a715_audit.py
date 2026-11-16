# -*- coding: utf-8 -*-
"""Independent audit of rollback and production isolation. No production keys."""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.external_witness import LocalFileWitness, MemoryWitness, judge, require_high_risk
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.registry_durability import acl_text, assert_registry_acl, assess
from cognitive_memory.storage.trust_registry import (
    empty_registry,
    load_registry,
    register_anchor,
    save_registry,
    set_lifecycle,
)
from test_cbcc_m2a711_trust import _anchor


def _snapshot(registry: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for suffix in ("", ".seal", ".generation", ".previous", ".revocations.jsonl"):
        source = Path(str(registry) + suffix) if suffix else registry
        if source.is_file():
            (destination / source.name).write_bytes(source.read_bytes())


def _restore(registry: Path, destination: Path) -> None:
    for suffix in ("", ".seal", ".generation", ".previous", ".revocations.jsonl"):
        current = Path(str(registry) + suffix) if suffix else registry
        if current.is_file():
            current.unlink()
    for item in destination.iterdir():
        (registry.parent / item.name).write_bytes(item.read_bytes())


def _registered(base: Path):
    key = Ed25519PrivateKey.generate()
    registry = base / "registry.json"
    save_registry(registry, empty_registry())
    record = register_anchor(registry, _anchor("approver", key, "operation_approver"))
    return registry, record


class AuditTests(unittest.TestCase):
    def test_full_local_restore_reactivates_a_revoked_fingerprint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            registry, record = _registered(base)
            fingerprint = record["fingerprint"]
            local = LocalFileWitness(base / "witness.json")
            local.commit(int(assess(registry)["generation"]), set())
            _snapshot(registry, base / "before-revoke")
            witness_before = base / "witness-before-revoke.json"
            shutil.copyfile(local.path, witness_before)
            set_lifecycle(registry, "approver", 1, "REVOKED")
            self.assertEqual(load_registry(registry)["anchors"][0]["lifecycle"], "REVOKED")
            external = MemoryWitness()
            external.commit(int(assess(registry)["generation"]), {fingerprint})
            local.commit(int(assess(registry)["generation"]), {fingerprint})
            _restore(registry, base / "before-revoke")
            shutil.copyfile(witness_before, local.path)
            restored = load_registry(registry)
            self.assertEqual(restored["anchors"][0]["lifecycle"], "ACTIVE")
            self.assertEqual(restored["anchors"][0]["fingerprint"], fingerprint)
            refused = judge(registry, external)
            self.assertEqual(refused["status"], "RECONCILE_REQUIRED")
            self.assertFalse(refused["high_risk_allowed"])
            with self.assertRaises(IsolatedMigrationError) as stopped:
                require_high_risk(refused)
            self.assertEqual(str(stopped.exception), "RECONCILE_REQUIRED")
            self.assertTrue(judge(registry, local)["high_risk_allowed"])
            external.reachable = False
            offline = judge(registry, external)
            self.assertEqual(offline["reason"], "witness_unavailable")
            self.assertFalse(offline["high_risk_allowed"])

    def test_witness_refuses_to_rewind_itself(self) -> None:
        witness = MemoryWitness()
        witness.commit(2, {"abc"})
        with self.assertRaises(IsolatedMigrationError) as rewound:
            witness.commit(1, {"abc"})
        self.assertEqual(str(rewound.exception), "witness_rollback_rejected")
        with self.assertRaises(IsolatedMigrationError):
            witness.commit(2, set())

    def test_production_registry_path_stays_refused(self) -> None:
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        with self.assertRaises(IsolatedMigrationError) as refused:
            save_registry(PRODUCTION_TRUST_REGISTRY, empty_registry())
        self.assertEqual(str(refused.exception), "production_registry_not_confirmed")
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage" / "admitted_037.py"
        production = source.with_name("production_037.py")
        self.assertNotIn(b"external_witness", source.read_bytes())
        self.assertNotIn(b"external_witness", production.read_bytes())
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), "a3f0589ec3ad34748741a0f8eba196b5c2ce77848d89802bf444f03a7cb38b97")
        self.assertEqual(hashlib.sha256(production.read_bytes()).hexdigest(), "889901f657caaaeb399b342fe49c5555ca5108cba4828335b49974ee5955e6fe")

    def test_acl_checker_misses_an_inherited_modify_ace(self) -> None:
        import cognitive_memory.storage.registry_durability as durability
        original = durability.acl_text
        durability.acl_text = lambda path: r"C:\temp\registry.json THINKBOOK\CodexSandboxUsers:(I)(M)"
        try:
            assert_registry_acl(Path("registry.json"))
        finally:
            durability.acl_text = original
        self.assertTrue(callable(acl_text))
