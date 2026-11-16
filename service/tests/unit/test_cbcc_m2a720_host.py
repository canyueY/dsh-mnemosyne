# -*- coding: utf-8 -*-
"""Single-host trust lifecycle. Local admin rollback is out of scope, not a pass."""
from __future__ import annotations

import hashlib
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.host_recovery import reconcile_copies
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_client_api import FORKED, RECOVERY_REQUIRED, REVOKED, STALE, TRUSTED, UNTRUSTED


def _host(tmp: Path) -> SingleHost:
    host = SingleHost(tmp / "trust")
    host.initialize()
    return host


class SingleHostTests(unittest.TestCase):
    def test_lifecycle_revoke_survives_restart(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            host = _host(root)
            self.assertEqual(host.client.get_trust_status(), TRUSTED)
            self.assertFalse(host.resists_local_admin)
            self.assertEqual(host.client.verify_delegation("trust_authority_admin"), UNTRUSTED)
            self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            self.assertEqual(host.client.verify_node("node-old"), REVOKED)
            host.shutdown()
            restarted = SingleHost(root / "trust")
            self.assertEqual(restarted.start(), TRUSTED)
            self.assertEqual(restarted.client.verify_node("node-old"), REVOKED)
            self.assertEqual(restarted.client.require_trust(), None)
            source = Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage"
            self.assertEqual(hashlib.sha256((source / "admitted_037.py").read_bytes()).hexdigest(), "a3f0589ec3ad34748741a0f8eba196b5c2ce77848d89802bf444f03a7cb38b97")
            self.assertEqual(hashlib.sha256((source / "production_037.py").read_bytes()).hexdigest(), "889901f657caaaeb399b342fe49c5555ca5108cba4828335b49974ee5955e6fe")

    def test_faults_fail_closed_except_a_full_local_restore(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            host = _host(root)
            trust = root / "trust"
            backup = root / "backup"
            shutil.copytree(trust, backup)
            self.assertEqual(host.revoke_node("node-old", crash="before_ledger"), TRUSTED)
            self.assertNotIn("node-old", host.revoked_ids())
            self.assertEqual(host.revoke_node("node-old", crash="during_ledger"), RECOVERY_REQUIRED)
            shutil.rmtree(trust)
            shutil.copytree(backup, trust)
            host = SingleHost(trust)
            self.assertEqual(host.start(), TRUSTED)
            self.assertEqual(host.revoke_node("node-old", crash="after_ledger"), RECOVERY_REQUIRED)
            recovered = SingleHost(trust)
            self.assertEqual(recovered.start(), TRUSTED)
            self.assertIn("node-old", recovered.revoked_ids())
            ledger = trust / "ledger.json"
            original = ledger.read_bytes()
            ledger.write_bytes(b"{")
            self.assertEqual(SingleHost(trust).start(), RECOVERY_REQUIRED)
            ledger.write_bytes(original)
            (trust / "pin.json").write_text("{", encoding="utf-8")
            self.assertEqual(SingleHost(trust).start(), RECOVERY_REQUIRED)
            shutil.rmtree(trust)
            shutil.copytree(backup, trust)
            current = SingleHost(trust)
            current.start()
            current.revoke_node("node-old")
            shutil.copyfile(backup / "ledger.json", trust / "ledger.json")
            self.assertEqual(SingleHost(trust).start(), STALE)
            shutil.rmtree(trust)
            shutil.copytree(backup, trust)
            both = SingleHost(trust)
            self.assertEqual(both.start(), TRUSTED)
            self.assertFalse(both.resists_local_admin)
            self.assertNotIn("node-old", both.revoked_ids())
            primary = (trust / "ledger.json").read_bytes()
            other = bytearray(primary)
            other[-8:] = b"zzzzzzzz"
            report = reconcile_copies(primary, bytes(other), both.keys.load("authority").public_key())
            self.assertEqual(report["status"], RECOVERY_REQUIRED)
            self.assertIsNone(report["chosen"])
            agreed = reconcile_copies(primary, primary, both.keys.load("authority").public_key())
            self.assertFalse(agreed["latest_proven"])
            both.audit.fail = True
            with self.assertRaises(IsolatedMigrationError):
                both.revoke_node("another")
            self.assertEqual(both.rotate_authority(crash="during_rotation"), RECOVERY_REQUIRED)
            self.assertEqual(SingleHost(trust).start(), RECOVERY_REQUIRED)

    def test_sqlite_wal_and_disk_full_do_not_touch_production(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            database = Path(raw) / "dev.db"
            connection = sqlite3.connect(database)
            connection.execute("create table events(id integer)")
            connection.commit()
            connection.execute("begin")
            connection.execute("insert into events values (1)")
            connection.close()
            again = sqlite3.connect(database)
            self.assertEqual(again.execute("select count(*) from events").fetchone()[0], 0)
            again.close()
            host = _host(Path(raw) / "host")
            original = Path.write_bytes

            def full(self, data):
                if str(self).endswith(".tmp"):
                    raise OSError(28, "No space left on device")
                return original(self, data)

            Path.write_bytes = full
            try:
                self.assertEqual(host.revoke_node("node-old"), TRUSTED)
            finally:
                Path.write_bytes = original
            self.assertNotIn("node-old", host.revoked_ids())
            self.assertNotIn(b"trust_client_api", (Path(__file__).resolve().parents[2] / "src" / "cognitive_memory" / "storage" / "admitted_037.py").read_bytes())
