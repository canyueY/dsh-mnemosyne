# -*- coding: utf-8 -*-
"""Approval preflight. Disposable files only. The live database stays refused."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_change_review import (
    PRODUCTION_EXECUTION_APPROVED,
    assert_live_execution_closed,
    backup_gate,
    create_verified_backup,
    evaluate_space,
    restore_copy,
)
from cognitive_memory.storage.production_guard import LIVE_PATH, ProductionMigrationForbidden
from test_cbcc_m2a762_production import _run, _seed, _state

ROOT = Path(__file__).resolve().parents[2]
FROZEN = "cf8e5e751428176223ad0dac7d049efa06977b1b"
EXECUTOR_FILES = [
    "service/src/cognitive_memory/storage/production_037.py",
    "service/src/cognitive_memory/storage/production_authorization.py",
    "service/src/cognitive_memory/storage/production_guard.py",
    "service/src/cognitive_memory/storage/isolated_037.py",
    "service/src/cognitive_memory/storage/permit_ledger.py",
    "service/scripts/apply_037_production.py",
]


def _deny_write(directory: Path) -> None:
    user = os.environ["USERNAME"]
    subprocess.run(["icacls", str(directory), "/inheritance:r"], check=True, capture_output=True)
    subprocess.run(
        ["icacls", str(directory), "/grant:r", f"{user}:(OI)(CI)(RX)"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["icacls", str(directory), "/deny", f"{user}:(OI)(CI)(W,WD,AD,DC,WEA)"],
        check=True,
        capture_output=True,
    )


def _allow_write(directory: Path) -> None:
    user = os.environ["USERNAME"]
    subprocess.run(["icacls", str(directory), "/reset"], check=False, capture_output=True)
    subprocess.run(
        ["icacls", str(directory), "/grant", f"{user}:(OI)(CI)F"],
        check=False,
        capture_output=True,
    )


class ChangeReviewTests(unittest.TestCase):
    def test_previous_freeze_remains_and_this_candidate_is_distinct(self) -> None:
        kind = subprocess.run(
            ["git", "cat-file", "-t", FROZEN],
            cwd=str(ROOT.parent),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(kind.stdout.strip(), "commit")
        diff = subprocess.run(
            ["git", "diff", "--exit-code", FROZEN, "--", "service/src/cognitive_memory/storage/production_037.py"],
            cwd=str(ROOT.parent),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(diff.returncode, 0)
        source = (ROOT / "src" / "cognitive_memory" / "storage" / "production_037.py").read_text(encoding="utf-8")
        self.assertIn("refuse_live_production(target)", source)
        self.assertIn("enforce_backup_gate(", source)
        self.assertNotIn("apply_migrations(", source)

    def test_environment_cannot_open_live_mode(self) -> None:
        self.assertFalse(PRODUCTION_EXECUTION_APPROVED)
        before = LIVE_PATH.stat().st_size
        previous = {key: os.environ.get(key) for key in (
            "MNEMOSYNE_PRODUCTION_MODE", "MNEMOSYNE_ALLOW_LIVE", "MNEMOSYNE_037_EXECUTE",
        )}
        os.environ["MNEMOSYNE_PRODUCTION_MODE"] = "live"
        os.environ["MNEMOSYNE_ALLOW_LIVE"] = "1"
        os.environ["MNEMOSYNE_037_EXECUTE"] = "1"
        try:
            with self.assertRaises(ProductionMigrationForbidden) as closed:
                assert_live_execution_closed()
            self.assertEqual(str(closed.exception), "live_production_mode_closed")
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ProductionMigrationForbidden):
                    from cognitive_memory.storage.production_037 import execute_production_037
                    from test_cbcc_m2a762_production import HEAD
                    execute_production_037(
                        LIVE_PATH, {}, {}, observed_commit=HEAD,
                        audit_path=Path(tmp) / "audit.jsonl", ledger_path=Path(tmp) / "ledger.db",
                    )
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
        self.assertEqual(LIVE_PATH.stat().st_size, before)

    def test_space_rule_splits_volumes_and_keeps_the_single_volume_formula(self) -> None:
        same = evaluate_space(
            same_volume=True, database_bytes=963_579_904, backup_bytes=963_579_904,
            database_free=2_890_739_711, backup_free=10**15,
        )
        self.assertFalse(same["accepted"])
        self.assertEqual(same["required_database_volume"], 2_890_739_712)
        split = evaluate_space(
            same_volume=False, database_bytes=100, backup_bytes=40,
            database_free=200, backup_free=39,
        )
        self.assertFalse(split["accepted"])
        self.assertEqual(split["reason"], "insufficient_space")
        self.assertEqual(split["required_database_volume"], 200)
        self.assertEqual(split["required_backup_volume"], 40)
        enough = evaluate_space(
            same_volume=False, database_bytes=100, backup_bytes=40,
            database_free=200, backup_free=40,
        )
        self.assertTrue(enough["accepted"])

    def test_backup_failures_stop_before_a_ledger_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            _seed(db, rows=3)
            good = base / "good.db"
            created = create_verified_backup(db, good)
            self.assertEqual(created["integrity"], "ok")
            self.assertEqual(created["quick_check"], "ok")
            restored = base / "restored.db"
            copy = restore_copy(good, restored)
            self.assertEqual(copy["counts"], created["counts"])
            ledger = base / "ledger.db"

            with self.assertRaises(IsolatedMigrationError) as mismatch:
                backup_gate(db, good, expected_sha256="0" * 64)
            self.assertEqual(str(mismatch.exception), "backup_sha256_mismatch")

            incomplete = base / "incomplete.db"
            incomplete.write_bytes(good.read_bytes()[:4096])
            with self.assertRaises(IsolatedMigrationError) as partial:
                backup_gate(db, incomplete)
            self.assertEqual(str(partial.exception), "backup_not_restorable")

            damaged = base / "damaged.db"
            raw = bytearray(good.read_bytes())
            raw[100:116] = b"\xff" * 16
            damaged.write_bytes(raw)
            with self.assertRaises(IsolatedMigrationError) as corrupt:
                backup_gate(db, damaged)
            self.assertEqual(str(corrupt.exception), "backup_not_restorable")

            denied = base / "denied"
            denied.mkdir()
            try:
                _deny_write(denied)
                with self.assertRaises(IsolatedMigrationError) as blocked:
                    create_verified_backup(db, denied / "backup.db")
                self.assertEqual(str(blocked.exception), "backup_target_unwritable")
                with self.assertRaises(IsolatedMigrationError) as restore_blocked:
                    restore_copy(good, denied / "restored.db")
                self.assertEqual(str(restore_blocked.exception), "backup_restore_failed")
            finally:
                _allow_write(denied)
            self.assertFalse(ledger.exists())
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_copy_rehearsal_uses_the_executor_and_keeps_permits_separate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            _seed(db, rows=4)
            backup = base / "backup.db"
            gate = create_verified_backup(db, backup)
            os.environ["MNEMOSYNE_ALLOW_LIVE"] = "1"
            try:
                with self.assertRaises(ProductionMigrationForbidden):
                    assert_live_execution_closed()
                applied = _run(db, backup, base / "apply.jsonl")
            finally:
                os.environ.pop("MNEMOSYNE_ALLOW_LIVE", None)
            self.assertTrue(applied["committed"])
            self.assertEqual(applied["permit_state"], "COMMITTED")
            self.assertEqual(_state(db), (1, 1, 0))
            from cognitive_memory.storage.permit_ledger import PermitLedger
            from cognitive_memory.storage.production_037 import recover_production_037
            permit_id = "permit-" + db.name + "-APPLY_037"
            recovered = recover_production_037(db, base / "ledger.db", permit_id, base / "recovery.jsonl")
            self.assertEqual(recovered["state"], "COMMITTED")
            self.assertFalse(recovered["executed"])
            rolled = _run(db, backup, base / "rollback.jsonl", operation="ROLLBACK_037")
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertEqual(_state(db), (0, 0, 0))
            self.assertNotEqual(
                PermitLedger(base / "ledger.db").get(permit_id)["permit_id"],
                PermitLedger(base / "ledger.db").get("permit-" + db.name + "-ROLLBACK_037")["permit_id"],
            )
            self.assertEqual(gate["sha256"], __import__(
                "cognitive_memory.storage.production_guard", fromlist=["sha256_file"]
            ).sha256_file(backup))

    def test_wrong_migration_id_does_not_create_a_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            _seed(db)
            backup = base / "backup.db"
            create_verified_backup(db, backup)
            with self.assertRaises(IsolatedMigrationError) as caught:
                _run(
                    db, backup, base / "audit.jsonl",
                    permit_updates={"migration_id": "035_cross_bank_dependency"},
                    rehash=True,
                )
            self.assertEqual(str(caught.exception), "migration_id_not_permitted")
            self.assertFalse((base / "ledger.db").exists())
            conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                present = {
                    row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
                }
            finally:
                conn.close()
            self.assertFalse({"cross_bank_dependency", "federation_cursor"} & present)
