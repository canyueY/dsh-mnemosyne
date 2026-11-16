# -*- coding: utf-8 -*-
"""Witness protocol tests. The store is not a production trust boundary."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.registry_durability import assess
from cognitive_memory.storage.trust_registry import empty_registry, load_registry, register_anchor, save_registry, set_lifecycle
from cognitive_memory.storage.trust_witness_protocol import (
    WitnessAdmission,
    WitnessNode,
    canonical,
    digest_of,
    fingerprint,
    publisher_request,
    sign_publisher,
)
from test_cbcc_m2a711_trust import _anchor


def _node():
    publisher = Ed25519PrivateKey.generate()
    witness = Ed25519PrivateKey.generate()
    node = WitnessNode("witness-rehearsal", "rehearsal-trust-domain", witness, publisher.public_key())
    admission = WitnessAdmission({fingerprint(witness): witness.public_key()})
    return node, publisher, admission


def _commit(node, publisher, **kwargs):
    request = publisher_request(node, **kwargs)
    return node.commit(request, sign_publisher(publisher, request), "challenge")


def _observe(registry: Path) -> dict:
    journal = Path(str(registry) + ".revocations.jsonl")
    revoked = []
    if journal.is_file():
        for line in journal.read_text(encoding="utf-8").splitlines():
            if line.strip():
                revoked.append(json.loads(line)["fingerprint"])
    document = load_registry(registry)
    return {
        "generation": int(assess(registry)["generation"]),
        "registry_revision": max(int(item["revision"]) for item in document["anchors"]),
        "registry_digest": hashlib.sha256(registry.read_bytes()).hexdigest(),
        "revocations": revoked,
    }


class WitnessProtocolTests(unittest.TestCase):
    def test_canonical_digest_ignores_dict_order(self) -> None:
        self.assertEqual(digest_of({"b": 1, "a": 2}), digest_of({"a": 2, "b": 1}))
        self.assertEqual(canonical({"b": 1, "a": 2}), b'{"a":2,"b":1}')

    def test_protocol_rejects_rewind_replay_and_unavailable(self) -> None:
        node, publisher, admission = _node()
        signed = _commit(node, publisher, request_id="a", generation=1, revision=1, registry_digest="a" * 64, revocations=[], issued_at="2026-11-16T00:00:00Z")
        forged = Ed25519PrivateKey.generate()
        request = publisher_request(node, request_id="forged", generation=99, revision=1, registry_digest="b" * 64, revocations=[], issued_at="2026-11-16T00:02:00Z")
        with self.assertRaises(IsolatedMigrationError) as forged_error:
            node.commit(request, sign_publisher(forged, request), "challenge")
        self.assertEqual(str(forged_error.exception), "witness_rejected")
        self.assertEqual(node.generation(), 1)
        old = node.read("one")
        judged = admission.judge({"generation": 1, "registry_revision": 1, "registry_digest": "a" * 64, "revocations": []}, old, challenge="two")
        self.assertEqual(judged["reason"], "witness_rejected")
        broken = json.loads(json.dumps(signed))
        broken["witness_signature"] = base64.b64encode(b"\x00" * 64).decode("ascii")
        self.assertEqual(admission.judge({"generation": 1, "registry_revision": 1, "registry_digest": "a" * 64, "revocations": []}, broken, challenge="challenge")["reason"], "witness_rejected")
        replaced = json.loads(json.dumps(signed))
        replaced["state"]["witness_key_id"] = "0" * 64
        self.assertEqual(admission.judge({"generation": 1, "registry_revision": 1, "registry_digest": "a" * 64, "revocations": []}, replaced, challenge="challenge")["reason"], "witness_rejected")
        with self.assertRaises(IsolatedMigrationError):
            _commit(node, publisher, request_id="back", generation=0, revision=1, registry_digest="a" * 64, revocations=[], issued_at="2026-11-16T00:03:00Z")
        pending = publisher_request(node, request_id="timeout", generation=2, revision=1, registry_digest="c" * 64, revocations=[], issued_at="2026-11-16T00:04:00Z")
        pending_signature = sign_publisher(publisher, pending)
        node.lose_response = True
        with self.assertRaises(IsolatedMigrationError) as unknown:
            node.commit(pending, pending_signature, "challenge")
        self.assertEqual(str(unknown.exception), "witness_commit_unknown")
        self.assertTrue(unknown.exception.committed)
        unknown_judgment = admission.judge(None, None, challenge="x", failure="witness_commit_unknown")
        self.assertFalse(unknown_judgment["high_risk_allowed"])
        node.lose_response = False
        again = node.commit(pending, pending_signature, "challenge")
        self.assertEqual(again["state"]["generation"], 2)
        node.reachable = False
        self.assertEqual(admission.judge(None, None, challenge="x", failure="witness_unavailable")["reason"], "witness_unavailable")
        with self.assertRaises(IsolatedMigrationError) as offline:
            node.read("later")
        self.assertEqual(str(offline.exception), "witness_unavailable")

    def test_concurrent_update_and_rotation_do_not_fork(self) -> None:
        node, publisher, admission = _node()
        first = publisher_request(node, request_id="left", generation=1, revision=1, registry_digest="a" * 64, revocations=[], issued_at="2026-11-16T00:00:00Z")
        second = publisher_request(node, request_id="right", generation=1, revision=1, registry_digest="b" * 64, revocations=[], issued_at="2026-11-16T00:00:01Z")
        errors = []

        def send(request):
            try:
                node.commit(request, sign_publisher(publisher, request), "race")
            except IsolatedMigrationError as exc:
                errors.append(str(exc))

        threads = [threading.Thread(target=send, args=(first,)), threading.Thread(target=send, args=(second,))]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, ["witness_conflict"])
        self.assertEqual(node.generation(), 1)
        rotated = node.rotate_witness_key(Ed25519PrivateKey.generate(), "2026-11-16T00:05:00Z")
        admission.accept_rotation(rotated)
        response = node.read("after-rotation")
        judged = admission.judge({"generation": 1, "registry_revision": 1, "registry_digest": node.head["registry_digest"], "revocations": []}, response, challenge="after-rotation")
        self.assertEqual(judged["reason"], "witness_agrees")
        self.assertFalse(judged["production_rollback_guarantee"])
        with self.assertRaises(IsolatedMigrationError):
            WitnessNode("x", "mnemosyne_037_production", Ed25519PrivateKey.generate(), publisher.public_key())

    def test_same_host_process_can_read_the_public_head_only(self) -> None:
        node, publisher, _admission = _node()
        _commit(node, publisher, request_id="p", generation=1, revision=1, registry_digest="d" * 64, revocations=[], issued_at="2026-11-16T00:00:00Z")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "head.json"
            node.save(path)
            self.assertNotIn("private", path.read_text(encoding="utf-8"))
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
            completed = subprocess.run(
                [sys.executable, "-c", "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['head']['generation'])", str(path)],
                capture_output=True, text=True, env=env, check=False,
            )
            self.assertEqual(completed.stdout.strip(), "1")
            self.assertFalse(node.production_boundary)


class RegistryRollbackTests(unittest.TestCase):
    def test_full_local_restore_disagrees_with_the_witness(self) -> None:
        node, publisher, admission = _node()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            registry = base / "registry.json"
            key = Ed25519PrivateKey.generate()
            save_registry(registry, empty_registry())
            record = register_anchor(registry, _anchor("approver", key, "operation_approver"))
            observed = _observe(registry)
            _commit(node, publisher, request_id="r1", generation=observed["generation"], revision=observed["registry_revision"], registry_digest=observed["registry_digest"], revocations=[], issued_at="2026-11-16T00:00:00Z")
            bundle = base / "before"
            bundle.mkdir()
            for suffix in ("", ".seal", ".generation", ".previous", ".revocations.jsonl"):
                source = Path(str(registry) + suffix)
                if source.is_file():
                    (bundle / source.name).write_bytes(source.read_bytes())
            witness_before = base / "witness-before.json"
            node.save(witness_before)
            node._path = None
            set_lifecycle(registry, "approver", 1, "REVOKED")
            revoked = _observe(registry)
            _commit(node, publisher, request_id="r2", generation=revoked["generation"], revision=revoked["registry_revision"], registry_digest=revoked["registry_digest"], revocations=revoked["revocations"], issued_at="2026-11-16T00:01:00Z")
            for suffix in ("", ".seal", ".generation", ".previous", ".revocations.jsonl"):
                current = Path(str(registry) + suffix)
                if current.is_file():
                    current.unlink()
            for item in bundle.iterdir():
                shutil.copyfile(item, registry.parent / item.name)
            restored = _observe(registry)
            self.assertEqual(restored["revocations"], [])
            self.assertEqual(load_registry(registry)["anchors"][0]["fingerprint"], record["fingerprint"])
            response = node.read("fresh")
            judgment = admission.judge(restored, response, challenge="fresh")
            self.assertEqual(judgment["reason"], "local_behind")
            self.assertFalse(judgment["high_risk_allowed"])
            self.assertFalse(judgment["production_rollback_guarantee"])
            node.load_public_head(witness_before)
            dual = admission.judge(_observe(registry), node.read("dual"), challenge="dual")
            self.assertEqual(dual["reason"], "witness_agrees")
            self.assertFalse(dual["production_rollback_guarantee"])
            source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage" / "production_037.py"
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), "889901f657caaaeb399b342fe49c5555ca5108cba4828335b49974ee5955e6fe")
            self.assertNotIn(b"trust_witness_protocol", source.read_bytes())
