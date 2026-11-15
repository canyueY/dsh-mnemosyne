# -*- coding: utf-8 -*-
"""A matching backup hash is not permission to run 037."""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.backup_integrity_gate import enforce_backup_gate, space_budget
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import execute_production_037, sqlite_handle_identity
from test_cbcc_m2a762_production import HEAD, _freeze_backup, _permit, _run, _seed, _state


def _deny_write(directory: Path) -> None:
    user = os.environ["USERNAME"]
    subprocess.run(["icacls", str(directory), "/inheritance:r"], check=True, capture_output=True)
    subprocess.run(["icacls", str(directory), "/grant:r", f"{user}:(OI)(CI)(RX)"], check=True, capture_output=True)
    subprocess.run(
        ["icacls", str(directory), "/deny", f"{user}:(OI)(CI)(W,WD,AD,DC,WEA)"],
        check=True,
        capture_output=True,
    )


def _allow_write(directory: Path) -> None:
    user = os.environ["USERNAME"]
    subprocess.run(["icacls", str(directory), "/reset"], check=False, capture_output=True)
    subprocess.run(["icacls", str(directory), "/grant", f"{user}:(OI)(CI)F"], check=False, capture_output=True)


class BackupGateTests(unittest.TestCase):
    def test_space_budget_charges_the_restore_copy(self) -> None:
        same = space_budget(
            database_bytes=963_579_904,
            backup_bytes=963_579_904,
            restore_bytes=963_579_904,
            database_volume="VOL",
            backup_volume="VOL",
            restore_volume="VOL",
        )
        self.assertEqual(same["VOL"], 963_579_904 * 4)
        split = space_budget(
            database_bytes=100,
            backup_bytes=40,
            restore_bytes=40,
            database_volume="DB",
            backup_volume="BK",
            restore_volume="RS",
        )
        self.assertEqual(split, {"DB": 200, "RS": 40})

    def test_damaged_backup_with_its_own_hash_does_not_consume_a_permit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=4)
            _freeze_backup(db, backup)
            permit, approval = _permit(db, backup)
            raw = bytearray(backup.read_bytes())
            raw[100:116] = b"\xff" * 16
            backup.write_bytes(raw)
            from cognitive_memory.storage.production_authorization import sign_permit
            from cognitive_memory.storage.production_guard import sha256_file
            from test_cbcc_m2a762_production import SIGNER, _now
            permit["backup_sha256"] = sha256_file(backup)
            approval = sign_permit(
                permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
                valid_from=_now(-1), valid_until=_now(2),
            )
            self.assertEqual(permit["backup_sha256"], sha256_file(backup))
            os.environ["MNEMOSYNE_SKIP_BACKUP"] = "1"
            try:
                with self.assertRaises(IsolatedMigrationError) as caught:
                    execute_production_037(
                        db, permit, approval, observed_commit=HEAD,
                        audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                    )
            finally:
                os.environ.pop("MNEMOSYNE_SKIP_BACKUP", None)
            self.assertEqual(str(caught.exception), "backup_not_restorable")
            self.assertFalse((base / "ledger.db").exists())
            self.assertEqual(_state(db), (0, 0, 0))

    def test_truncated_schema_forbidden_and_preexisting_037_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            _seed(db, rows=2)
            cases = {
                "truncated": self._truncate,
                "schema": self._break_schema,
                "forbidden": self._add_forbidden,
                "already": self._add_037,
            }
            expected = {
                "truncated": "backup_not_restorable",
                "schema": "backup_schema_mismatch",
                "forbidden": "backup_forbidden_schema",
                "already": "backup_already_has_037",
            }
            for name, mutate in cases.items():
                backup = base / f"{name}.db"
                _freeze_backup(db, backup)
                permit, approval = _permit(db, backup)
                mutate(backup)
                from cognitive_memory.storage.production_authorization import sign_permit
                from cognitive_memory.storage.production_guard import file_identity, sha256_file
                from test_cbcc_m2a762_production import SIGNER, _now
                ident = file_identity(backup)
                permit["backup_sha256"] = sha256_file(backup)
                permit["backup_identity"] = {
                    "volume_serial": ident["volume_serial"],
                    "file_index": int(ident["file_index"]),
                    "size": int(ident["size"]),
                }
                approval = sign_permit(
                    permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
                    valid_from=_now(-1), valid_until=_now(2),
                )
                with self.assertRaises(IsolatedMigrationError) as caught:
                    execute_production_037(
                        db, permit, approval, observed_commit=HEAD,
                        audit_path=base / f"{name}.jsonl", ledger_path=base / f"{name}-ledger.db",
                    )
                self.assertEqual(str(caught.exception), expected[name], name)
                self.assertFalse((base / f"{name}-ledger.db").exists())
            self.assertEqual(_state(db), (0, 0, 0))

    def test_restore_directory_and_post_check_replacement_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=3)
            _freeze_backup(db, backup)
            permit, approval = _permit(db, backup)
            good = backup.read_bytes()
            denied = base / "denied"
            denied.mkdir()
            try:
                _deny_write(denied)
                with self.assertRaises(IsolatedMigrationError) as blocked:
                    execute_production_037(
                        db, permit, approval, observed_commit=HEAD,
                        audit_path=base / "denied.jsonl", ledger_path=base / "denied-ledger.db",
                        restore_parent=denied,
                    )
                self.assertIn(str(blocked.exception), {"backup_restore_failed", "insufficient_space"})
            finally:
                _allow_write(denied)
            self.assertFalse((base / "denied-ledger.db").exists())

            def rewrite() -> None:
                blob = bytearray(backup.read_bytes())
                blob[-1] ^= 0x01
                backup.write_bytes(blob)

            with self.assertRaises(IsolatedMigrationError) as changed:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "changed.jsonl", ledger_path=base / "changed-ledger.db",
                    before_backup_recheck=rewrite,
                )
            self.assertEqual(str(changed.exception), "backup_changed")
            self.assertFalse((base / "changed-ledger.db").exists())
            backup.write_bytes(good)
            replacement = base / "other.db"
            _seed(replacement, rows=5)
            def swap() -> None:
                backup.unlink()
                shutil.copyfile(replacement, backup)
            with self.assertRaises(IsolatedMigrationError) as replaced:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "replaced.jsonl", ledger_path=base / "replaced-ledger.db",
                    before_backup_recheck=swap,
                )
            self.assertEqual(str(replaced.exception), "backup_changed")
            fresh = base / "fresh.db"
            _freeze_backup(db, fresh)
            fresh_permit, _fresh_approval = _permit(db, fresh)
            with self.assertRaises(IsolatedMigrationError) as interrupted:
                enforce_backup_gate(
                    target=db,
                    backup=fresh,
                    expected_sha256=fresh_permit["backup_sha256"],
                    expected_digest=fresh_permit["backup_digest"],
                    backup_identity=fresh_permit["backup_identity"],
                    identify_open=sqlite_handle_identity,
                    fault="interrupt_restore",
                )
            self.assertEqual(str(interrupted.exception), "backup_restore_failed")
            self.assertFalse(list(base.glob("restore-proof-*")))

    def test_failed_backup_can_be_retried_without_skipping_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=2)
            _freeze_backup(db, backup)
            permit, approval = _permit(db, backup)
            saved = backup.read_bytes()
            backup.write_bytes(saved[:2048])
            with self.assertRaises(IsolatedMigrationError):
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "first.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertFalse((base / "ledger.db").exists())
            backup.write_bytes(saved)
            applied = execute_production_037(
                db, permit, approval, observed_commit=HEAD,
                audit_path=base / "second.jsonl", ledger_path=base / "ledger.db",
            )
            self.assertTrue(applied["committed"])
            self.assertEqual(applied["backup_gate"]["integrity"], "ok")
            self.assertGreater(applied["backup_gate"]["timings"]["restore"], 0)
            self.assertEqual(_state(db)[:2], (1, 1))
            rolled = _run(db, backup, base / "rollback.jsonl", operation="ROLLBACK_037")
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertEqual(_state(db), (0, 0, 0))

    def test_missing_backup_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "missing.db"
            _seed(db)
            _freeze_backup(db, base / "real.db")
            permit, approval = _permit(db, base / "real.db")
            permit["backup_path"] = str(backup)
            from cognitive_memory.storage.production_authorization import sign_permit
            from test_cbcc_m2a762_production import SIGNER, _now
            approval = sign_permit(
                permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
                valid_from=_now(-1), valid_until=_now(2),
            )
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "backup_missing")
            self.assertFalse((base / "ledger.db").exists())

    @staticmethod
    def _truncate(path: Path) -> None:
        path.write_bytes(path.read_bytes()[:1024])

    @staticmethod
    def _break_schema(path: Path) -> None:
        conn = sqlite3.connect(path)
        conn.execute("DELETE FROM schema_migrations")
        conn.commit()
        conn.close()

    @staticmethod
    def _add_forbidden(path: Path) -> None:
        conn = sqlite3.connect(path)
        conn.execute(
            "INSERT INTO schema_migrations(id, applied_at) VALUES ('035_cross_bank_dependency', '2020-01-01T00:00:00Z')"
        )
        conn.commit()
        conn.close()

    @staticmethod
    def _add_037(path: Path) -> None:
        conn = sqlite3.connect(path)
        conn.execute("CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)")
        conn.execute(
            "INSERT INTO schema_migrations(id, applied_at) VALUES ('037_events_recorded_index', '2020-01-01T00:00:00Z')"
        )
        conn.commit()
        conn.close()
