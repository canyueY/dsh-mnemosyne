# -*- coding: utf-8 -*-
"""Permit consumption, signature checks, and recovery. Disposable databases only."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.permit_ledger import PermitLedger
from cognitive_memory.storage.production_037 import recover_production_037, sqlite_handle_identity
from cognitive_memory.storage.production_authorization import sign_permit
from cognitive_memory.storage.production_guard import file_identity, required_free_bytes
from test_cbcc_m2a762_production import SIGNER, _freeze_backup, _now, _permit, _run, _seed, _state


class AuthorizationTests(unittest.TestCase):
    def test_plain_approved_json_is_not_authorization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup")
            permit, _approval = _permit(db, backup)
            forged = {"decision": "approved", "permit_id": permit["permit_id"]}
            with self.assertRaises(IsolatedMigrationError) as caught:
                from cognitive_memory.storage.production_037 import execute_production_037
                from test_cbcc_m2a762_production import HEAD
                execute_production_037(
                    db, permit, forged, observed_commit=HEAD, audit_path=base / "a.jsonl",
                    ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "signature_required")
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_expired_signer_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup")
            permit, _approval = _permit(db, backup)
            expired = sign_permit(
                permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(-3),
                valid_from=_now(-3), valid_until=_now(-2),
            )
            from cognitive_memory.storage.production_037 import execute_production_037
            from test_cbcc_m2a762_production import HEAD
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, expired, observed_commit=HEAD, audit_path=base / "a.jsonl",
                    ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "signer_expired")

    def test_cbcc_anchor_is_not_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup")
            permit, approval = _permit(db, backup)
            approval["anchor_id"] = "expired-lab-anchor"
            approval["source"] = "cbcc"
            from cognitive_memory.storage.production_037 import execute_production_037
            from test_cbcc_m2a762_production import HEAD
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD, audit_path=base / "a.jsonl",
                    ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "cbcc_anchor_not_accepted_for_037")

    def test_same_permit_cannot_run_twice_and_concurrent_claim_loses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup")
            first = _run(db, backup, base / "a.jsonl")
            self.assertTrue(first["committed"])
            row = PermitLedger(base / "ledger.db").get("permit-" + db.name + "-APPLY_037")
            self.assertEqual(row["state"], "COMMITTED")
            from cognitive_memory.storage.permit_ledger import PermitError
            with self.assertRaises(PermitError) as consumed:
                PermitLedger(base / "ledger.db").claim(row["permit_id"], row["permit_sha256"])
            self.assertEqual(str(consumed.exception), "permit_not_consumable")

            other = base / "other.db"
            _seed(other)
            started = threading.Event()
            release = threading.Event()
            held: dict = {}

            def blocked() -> None:
                started.set()
                release.wait(5)

            def runner() -> None:
                try:
                    held["result"] = _run(
                        other, backup, base / "c.jsonl", after_claim=blocked, ledger_path=base / "ledger-2.db",
                    )
                except Exception as exc:
                    held["error"] = exc

            thread = threading.Thread(target=runner)
            thread.start()
            self.assertTrue(started.wait(5))
            with self.assertRaises(IsolatedMigrationError) as second:
                _run(other, backup, base / "d.jsonl", ledger_path=base / "ledger-2.db")
            self.assertEqual(str(second.exception), "permit_not_consumable")
            self.assertEqual(second.exception.durable["permit_state"], "EXECUTING")
            release.set()
            thread.join(5)
            self.assertTrue(held["result"]["committed"])

    def test_recovery_does_not_reexecute_and_stops_on_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            permit, _approval = _permit(db, backup)
            ledger = PermitLedger(base / "ledger.db")
            from cognitive_memory.storage.production_037 import permit_sha256
            ledger.approve(permit["permit_id"], permit_sha256(permit), "APPLY_037")
            ledger.claim(permit["permit_id"], permit_sha256(permit))
            recovered = recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recovery.jsonl")
            self.assertEqual(recovered["state"], "FAILED")
            self.assertFalse(recovered["executed"])
            self.assertEqual(_state(db)[:2], (0, 0))
            with self.assertRaises(IsolatedMigrationError) as caught:
                _run(db, backup, base / "again.jsonl")
            self.assertEqual(str(caught.exception), "permit_not_consumable")

            conn = sqlite3.connect(db)
            conn.execute("CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)")
            conn.commit()
            conn.close()
            mismatch_id = "permit-mismatch"
            ledger.approve(mismatch_id, "abc", "APPLY_037")
            ledger.claim(mismatch_id, "abc")
            with self.assertRaises(IsolatedMigrationError) as mismatch:
                recover_production_037(db, base / "ledger.db", mismatch_id, base / "mismatch.jsonl")
            self.assertEqual(str(mismatch.exception), "index_migration_mismatch")
            self.assertEqual(ledger.get(mismatch_id)["state"], "EXECUTING")

    def test_reconcile_when_commit_survived_without_success_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup")
            audit = base / "logs" / "audit.jsonl"

            def sabotage() -> None:
                for child in audit.parent.iterdir():
                    child.unlink()
                audit.parent.rmdir()
                audit.parent.write_text("blocked", encoding="utf-8")

            with self.assertRaises(IsolatedMigrationError) as caught:
                _run(db, backup, audit, ledger_path=base / "ledger.db", after_commit=sabotage)
            self.assertEqual(str(caught.exception), "audit_write_failed")
            self.assertTrue(caught.exception.committed)
            self.assertEqual(_state(db)[:2], (1, 1))
            permit_id = "permit-" + db.name + "-APPLY_037"
            self.assertEqual(PermitLedger(base / "ledger.db").get(permit_id)["state"], "COMMITTED")
            again = recover_production_037(db, base / "ledger.db", permit_id, base / "recovery.jsonl")
            self.assertEqual(again["state"], "COMMITTED")
            self.assertFalse(again["executed"])

    def test_connection_handle_matches_the_path_identity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "memory.db"
            _seed(db)
            conn = sqlite3.connect(db)
            try:
                opened = sqlite_handle_identity(conn, db)
                path_ident = file_identity(db)
                self.assertEqual(opened["file_index"], path_ident["file_index"])
                self.assertEqual(opened["volume_serial"], path_ident["volume_serial"])
            finally:
                conn.close()

    def test_space_threshold_is_not_the_observed_index_growth(self) -> None:
        database = 963_579_904
        backup = 963_579_904
        required = required_free_bytes(database_bytes=database, backup_bytes=backup)
        self.assertGreater(required, 7_151_616)
        self.assertEqual(required, backup + database + database)

    def test_wal_change_after_approval_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            for suffix in ("-wal", "-shm"):
                extra = Path(str(db) + suffix)
                if extra.exists():
                    extra.unlink()
            backup.write_bytes(b"backup")
            permit, approval = _permit(db, backup)
            conn = sqlite3.connect(db)
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("CREATE TABLE wal_touch(id INTEGER)")
            conn.commit()
            conn.close()
            from cognitive_memory.storage.production_037 import execute_production_037
            from test_cbcc_m2a762_production import HEAD
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD, audit_path=base / "a.jsonl",
                    ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "identity_mismatch")
            self.assertEqual(_state(db)[:2], (0, 0))


if __name__ == "__main__":
    unittest.main()
