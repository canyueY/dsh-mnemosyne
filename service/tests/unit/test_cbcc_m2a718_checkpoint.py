# -*- coding: utf-8 -*-
"""External publication, pins, and rollback limits. No production authority."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.checkpoint_publisher import CheckpointPublisher
from cognitive_memory.storage.client_pin import PinStore
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.recovery_manager import recover_authority, refuse_revoked_node
from cognitive_memory.storage.trust_authority_protocol import AuthorityLog, checkpoint_body
from cognitive_memory.storage.trust_client import TrustClient


def _body(log: AuthorityLog, **overrides):
    previous = log.head()["state_digest"] if log.head() else "0" * 64
    revision = 1 if log.head() is None else int(log.head()["authority_revision"]) + 1
    fields = {
        "trust_domain_id": log.trust_domain_id,
        "authority_id": log.authority_id,
        "authority_revision": revision,
        "generation": revision,
        "registry_digest": "a" * 64,
        "revocations": [],
        "previous_state_digest": previous,
        "issued_at": "2026-11-16T00:00:00Z",
        "expires_at": "2026-11-17T00:00:00Z",
        "key_id": log.authority_id,
        "node_id": "node-a",
        "principal_id": "owner-1",
    }
    fields.update(overrides)
    return checkpoint_body(**fields)


def _world(tmp: Path):
    key = Ed25519PrivateKey.generate()
    log = AuthorityLog("personal-domain", key)
    publisher = CheckpointPublisher(tmp / "external", key.public_key(), "personal-domain")
    return key, log, publisher


class PublicationTests(unittest.TestCase):
    def test_publisher_does_not_rewrite_or_invent_history(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            key, log, publisher = _world(tmp)
            first = log.append(_body(log, registry_digest="1" * 64))
            second = log.append(_body(log, registry_digest="2" * 64, revocations=["node-old"]))
            self.assertEqual(publisher.submit(first, "p1")["status"], "accepted")
            self.assertEqual(publisher.submit(first, "p1")["reason"], "idempotent")
            self.assertEqual(publisher.submit(second, "p2")["status"], "accepted")
            with self.assertRaises(IsolatedMigrationError) as shrunk:
                publisher._monotonic(second["checkpoint"], {**second["checkpoint"], "authority_revision": 3, "generation": 3, "revocations": []})
            self.assertEqual(str(shrunk.exception), "revocation_shrunk")
            self.assertEqual(len(publisher.store.entries()), 2)
            old = log.entries[0]
            self.assertEqual(publisher.submit(old, "replay")["status"], "rejected")
            self.assertEqual(publisher.store.head()["state_digest"], second["checkpoint"]["state_digest"])
            publisher.reachable = False
            third = log.append(_body(log, registry_digest="3" * 64, revocations=["node-old"]))
            unavailable = publisher.submit(third, "p3")
            self.assertEqual(unavailable["reason"], "publisher_unavailable")
            self.assertFalse(unavailable["committed"])
            self.assertEqual(len(publisher.store.entries()), 2)

    def test_unknown_commit_is_not_retried_as_a_different_checkpoint(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            key, log, publisher = _world(tmp)
            first = log.append(_body(log))
            publisher.lose_response = True
            unknown = publisher.submit(first, "once")
            self.assertEqual(unknown["status"], "commit_unknown")
            self.assertTrue(unknown["committed"])
            publisher.lose_response = False
            again = publisher.submit(first, "once")
            self.assertEqual(again["reason"], "idempotent")
            other = log.append(_body(log, registry_digest="b" * 64))
            conflict = publisher.submit(other, "once")
            self.assertEqual(conflict["reason"], "publication_conflict")
            self.assertEqual(publisher.store.head()["registry_digest"], "a" * 64)

    def test_concurrent_same_revision_and_a_fork_stop_a_second_head(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            key, log, publisher = _world(tmp)
            first = log.append(_body(log, registry_digest="1" * 64))
            publisher.submit(first, "base")
            left = log.append(_body(log, registry_digest="2" * 64))
            rival = AuthorityLog("personal-domain", key)
            rival.entries = list(log.entries[:-1])
            right_body = _body(rival, registry_digest="3" * 64)
            right = rival.append(right_body)
            errors = []

            def send(entry, request_id):
                errors.append(publisher.submit(entry, request_id)["status"])

            threads = [threading.Thread(target=send, args=(left, "left")), threading.Thread(target=send, args=(right, "right"))]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertIn("accepted", errors)
            self.assertIn("forked", errors)
            self.assertEqual(len(publisher.store.entries()), 2)
            self.assertEqual(len(publisher.store.forks()), 1)
            self.assertEqual(publisher.store.head()["registry_digest"] in {"2" * 64, "3" * 64}, True)


class PinAndRollbackTests(unittest.TestCase):
    def test_external_copy_detects_a_partial_rollback_but_not_every_copy(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            key, log, publisher = _world(tmp)
            first = log.append(_body(log, registry_digest="1" * 64))
            publisher.submit(first, "e1")
            early_history = log.export_history()
            early_external = publisher.store.export_history(log.authority_id, log.trust_domain_id)
            second = log.append(_body(log, registry_digest="2" * 64, revocations=["node-old"]))
            publisher.submit(second, "e2")
            full_history = log.export_history()
            full_external = publisher.store.export_history(log.authority_id, log.trust_domain_id)
            pin = PinStore(tmp / "pin.json")
            pin.bind_first(key.public_key(), full_history, verified_at="2026-11-16T00:02:00Z")
            client = TrustClient(key.public_key())
            local_ok = client.assess(history=full_history, external=full_external, pin=pin.read(), local_digest="2" * 64, online=True)
            self.assertEqual(local_ok["reason"], "copies_agree")
            self.assertFalse(local_ok["latest_proven"])
            rolled_local = client.assess(history=full_history, external=full_external, pin=pin.read(), local_digest="1" * 64, online=True)
            self.assertEqual(rolled_local["reason"], "local_registry_rolled_back")
            history_only = client.assess(history=early_history, external=full_external, pin=pin.read(), local_digest="1" * 64, online=True)
            self.assertEqual(history_only["reason"], "history_behind_pin")
            pin_file = json.loads((tmp / "pin.json").read_text(encoding="utf-8"))
            old_pin = PinStore(tmp / "old-pin.json")
            old_pin.bind_first(key.public_key(), early_history, verified_at="2026-11-16T00:00:00Z")
            pin_only = client.assess(history=full_history, external=full_external, pin=old_pin.read(), local_digest="2" * 64, online=True)
            self.assertEqual(pin_only["reason"], "pin_behind_external")
            external_only = client.assess(history=full_history, external=early_external, pin=pin.read(), local_digest="2" * 64, online=True)
            self.assertEqual(external_only["reason"], "external_disagrees")
            detectable = client.assess(history=early_history, external=full_external, pin=old_pin.read(), local_digest="1" * 64, online=True)
            self.assertEqual(detectable["reason"], "pin_behind_external")
            self.assertFalse(detectable["high_risk_allowed"])
            invisible = client.assess(history=early_history, external=early_external, pin=old_pin.read(), local_digest="1" * 64, online=True)
            self.assertEqual(invisible["reason"], "copies_agree")
            self.assertFalse(invisible["latest_proven"])
            self.assertTrue(invisible["high_risk_allowed"])
            offline = client.assess(history=full_history, external=full_external, pin=pin_file, local_digest="2" * 64, online=False)
            self.assertEqual(offline["reason"], "offline_pin_not_authorization")
            self.assertFalse(offline["high_risk_allowed"])

    def test_migration_keeps_the_same_authority_and_stops_a_second_writer(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            key, log, publisher = _world(tmp)
            first = log.append(_body(log, revocations=[]))
            second = log.append(_body(log, registry_digest="2" * 64, revocations=["node-old"]))
            publisher.submit(first, "m1")
            publisher.submit(second, "m2")
            history = publisher.store.export_history(log.authority_id, log.trust_domain_id)
            pin = PinStore(tmp / "client-a.json")
            pin.bind_first(key.public_key(), history, verified_at="2026-11-16T00:02:00Z")
            publisher.release()
            moved = CheckpointPublisher(tmp / "moved", key.public_key(), "personal-domain")
            moved.store.import_history(history, key.public_key())
            self.assertEqual(moved.authority_id, log.authority_id)
            third = log.append(_body(log, registry_digest="3" * 64, revocations=["node-old"]))
            self.assertEqual(moved.submit(third, "m3")["status"], "accepted")
            self.assertEqual(moved.store.head()["revocations"], ["node-old"])
            client_b = PinStore(tmp / "client-b.json")
            client_b.bind_first(key.public_key(), moved.store.export_history(log.authority_id, log.trust_domain_id), verified_at="2026-11-16T00:03:00Z")
            self.assertEqual(client_b.read()["authority_id"], pin.read()["authority_id"])
            history_path = tmp / "moved-history.json"
            history_path.write_bytes(moved.store.export_history(log.authority_id, log.trust_domain_id))
            public_path = tmp / "public.key"
            from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
            public_path.write_bytes(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))
            env = dict(os.environ)
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
            completed = subprocess.run([sys.executable, "-c", "import sys; from pathlib import Path; from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey; from cognitive_memory.storage.trust_authority_protocol import AuthorityLog; raw=Path(sys.argv[1]).read_bytes(); public=Ed25519PublicKey.from_public_bytes(Path(sys.argv[2]).read_bytes()); print(AuthorityLog.verify_history(raw, public)['count'])", str(history_path), str(public_path)], capture_output=True, text=True, env=env, check=False)
            self.assertEqual(completed.stdout.strip(), "3")
            occupied = CheckpointPublisher(tmp / "external", key.public_key(), "personal-domain")
            occupied.writer_id = "other"
            with self.assertRaises(IsolatedMigrationError) as dual:
                occupied._claim_writer()
            self.assertEqual(str(dual.exception), "dual_writer")
            source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage"
            self.assertEqual(hashlib.sha256((source / "admitted_037.py").read_bytes()).hexdigest(), "a3f0589ec3ad34748741a0f8eba196b5c2ce77848d89802bf444f03a7cb38b97")
            self.assertEqual(hashlib.sha256((source / "production_037.py").read_bytes()).hexdigest(), "889901f657caaaeb399b342fe49c5555ca5108cba4828335b49974ee5955e6fe")

    def test_recovery_nodes_and_a_replaced_key(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as raw:
            key = Ed25519PrivateKey.generate()
            log = AuthorityLog("personal-domain", key)
            first = log.append(_body(log, revocations=["node-old"]))
            with self.assertRaises(IsolatedMigrationError):
                refuse_revoked_node(first["checkpoint"], "node-old")
            with self.assertRaises(IsolatedMigrationError) as missing:
                recover_authority(material=None, successor=Ed25519PrivateKey.generate(), lost_authority_id=log.authority_id)
            self.assertEqual(str(missing.exception), "RECOVERY_REQUIRED")
            recorded = recover_authority(material="offline-recovery-present", successor=Ed25519PrivateKey.generate(), lost_authority_id=log.authority_id)
            self.assertNotEqual(recorded["successor_id"], log.authority_id)
            self.assertFalse(recorded["high_risk_allowed"])
            publisher = CheckpointPublisher(Path(raw) / "external", key.public_key(), "personal-domain")
            publisher.submit(first, "k1")
            forged = json.loads(json.dumps(first))
            forged["checkpoint"]["authority_id"] = "0" * 64
            forged["checkpoint"]["key_id"] = "0" * 64
            self.assertEqual(publisher.submit(forged, "forged")["reason"], "authority_replaced")
            broken = json.loads(json.dumps(first))
            broken["signature"] = "AA=="
            self.assertEqual(publisher.submit(broken, "bad-sig")["status"], "rejected")
