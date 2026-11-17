# -*- coding: utf-8 -*-
"""Offline 034 copy rehearsal for the 035 then 036 executor. Not the live database."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.migrate_035_036 import (
    Migration035Error,
    classify_state,
    execute_035_036,
    inspect_commit,
    restore_from_backup,
)
from cognitive_memory.storage.production_guard import LIVE_PATH, ProductionMigrationForbidden


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _make_034(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    for mid in (
        "033_scenario_membership_object_index",
        "034_tms_home_bank_grant_revision",
    ):
        conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)", (mid, "2026-11-15T00:00:00Z"))
    conn.execute("CREATE TABLE claims (id TEXT PRIMARY KEY, bank_id TEXT, surface TEXT)")
    conn.execute("INSERT INTO claims VALUES ('c1', 'bank-a', 'keep')")
    conn.execute("CREATE TABLE evidences (id TEXT PRIMARY KEY, bank_id TEXT)")
    conn.execute("INSERT INTO evidences VALUES ('e1', 'bank-a')")
    conn.execute("CREATE TABLE tms_beliefs (node_id TEXT, status TEXT, home_bank_id TEXT)")
    conn.execute("INSERT INTO tms_beliefs VALUES ('c1', 'in', 'bank-a')")
    conn.execute("CREATE TABLE agent_grants (id TEXT PRIMARY KEY, agent_id TEXT)")
    conn.execute("INSERT INTO agent_grants VALUES ('g1', 'agent:link')")
    conn.execute("CREATE TABLE knowledge_nodes (id TEXT PRIMARY KEY, status TEXT, scope_json TEXT)")
    conn.execute("INSERT INTO knowledge_nodes VALUES ('k1', 'validated', NULL)")
    conn.commit()
    conn.close()


class Migrate035036Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self.tmp.name) / "offline-034.db"
        _make_034(self.db)
        self.sha = _sha(self.db)
        self.backup = Path(self.tmp.name) / "backup"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _apply(self, **kwargs):
        return execute_035_036(
            self.db,
            expected_sha256=kwargs.pop("expected_sha256", self.sha),
            source_label="offline-synthetic",
            backup_dir=self.backup,
            **kwargs,
        )

    def test_live_path_is_refused_without_a_migration(self) -> None:
        with self.assertRaises(ProductionMigrationForbidden):
            execute_035_036(LIVE_PATH, expected_sha256="0" * 64, source_label="live")

    def test_034_becomes_035_then_036_and_a_repeat_is_idle(self) -> None:
        result = self._apply()
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["steps"], ["035_cross_bank_dependency", "036_execution_context_and_cursor"])
        conn = sqlite3.connect(self.db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM cross_bank_dependency").fetchone()[0], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 1)
        self.assertIsNone(conn.execute("SELECT scope_json FROM knowledge_nodes").fetchone()[0])
        self.assertEqual(classify_state(conn), "applied")
        conn.close()
        again = execute_035_036(self.db, expected_sha256=_sha(self.db), source_label="offline-synthetic")
        self.assertEqual(again["status"], "already_applied")

    def test_sha_mismatch_disk_and_foreign_permit_do_not_write(self) -> None:
        with self.assertRaises(Migration035Error) as mismatch:
            self._apply(expected_sha256="f" * 64)
        self.assertEqual(mismatch.exception.code, "sha256_mismatch")
        with self.assertRaises(Migration035Error) as disk:
            self._apply(probe_free=lambda _path: 0)
        self.assertEqual(disk.exception.code, "disk_space")
        with self.assertRaises(Migration035Error) as permit:
            self._apply(permit={"operation": "APPLY_037", "permit_id": "old"})
        self.assertEqual(permit.exception.code, "foreign_permit_rejected")
        conn = sqlite3.connect(self.db)
        self.assertNotIn("035_cross_bank_dependency", {row[0] for row in conn.execute("SELECT id FROM schema_migrations")})
        conn.close()

    def test_failure_before_035_commit_rolls_back(self) -> None:
        def phase(name: str) -> None:
            if name.startswith("before_commit_035"):
                raise Migration035Error("injected")

        with self.assertRaises(Migration035Error):
            self._apply(phase=phase)
        conn = sqlite3.connect(self.db)
        self.assertEqual(classify_state(conn), "ready")
        conn.close()

    def test_crash_after_035_commit_can_resume(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
        env["M035_DB"] = str(self.db)
        env["M035_SHA"] = self.sha
        env["M035_CRASH"] = "after_commit_035_cross_bank_dependency"
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("m035_worker.py"))],
            cwd=self.tmp.name,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 91)
        seen = inspect_commit(self.db)
        self.assertEqual(seen["status"], "resume_036")
        self.assertTrue(seen["rerun_allowed"])
        resumed = execute_035_036(self.db, expected_sha256=_sha(self.db), source_label="offline-synthetic")
        self.assertEqual(resumed["status"], "applied")

    def test_mixed_schema_stops(self) -> None:
        conn = sqlite3.connect(self.db)
        conn.execute("CREATE TABLE cross_bank_dependency (dependency_id TEXT PRIMARY KEY)")
        conn.commit()
        conn.close()
        self.sha = _sha(self.db)
        with self.assertRaises(Migration035Error) as mixed:
            self._apply()
        self.assertEqual(mixed.exception.code, "mixed_stop")

    def test_second_lock_is_rejected(self) -> None:
        lock = Path(str(self.db.resolve()) + ".035-036.lock")
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_RDWR)
        try:
            with self.assertRaises(Migration035Error) as busy:
                self._apply()
            self.assertEqual(busy.exception.code, "concurrent_execution")
        finally:
            os.close(fd)
            lock.unlink(missing_ok=True)

    def test_failure_before_036_commit_keeps_035(self) -> None:
        def phase(name: str) -> None:
            if name.startswith("before_commit_036"):
                raise Migration035Error("injected")

        with self.assertRaises(Migration035Error):
            self._apply(phase=phase)
        conn = sqlite3.connect(self.db)
        self.assertEqual(classify_state(conn), "resume_036")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0], 1)
        conn.close()
        resumed = execute_035_036(self.db, expected_sha256=_sha(self.db), source_label="offline-synthetic")
        self.assertEqual(resumed["status"], "applied")

    def test_changed_identity_aborts_before_schema_write(self) -> None:
        import cognitive_memory.storage.migrate_035_036 as mod

        real = mod.file_identity
        calls = {"n": 0}

        def wrapped(path: Path) -> dict:
            calls["n"] += 1
            ident = dict(real(path))
            if calls["n"] >= 2:
                ident["size"] = int(ident["size"]) + 1
            return ident

        mod.file_identity = wrapped
        try:
            with self.assertRaises(Migration035Error) as changed:
                self._apply()
            self.assertEqual(changed.exception.code, "identity_changed")
        finally:
            mod.file_identity = real
        conn = sqlite3.connect(self.db)
        self.assertEqual(classify_state(conn), "ready")
        conn.close()

    def test_hardlink_is_refused(self) -> None:
        linked = self.db.with_name("linked.db")
        try:
            os.link(self.db, linked)
        except OSError:
            self.skipTest("hardlink_not_created")
        with self.assertRaises(Migration035Error) as refused:
            self._apply()
        self.assertEqual(refused.exception.code, "hardlink_refused")

    def test_restore_uses_the_preimage_and_keeps_the_file_index(self) -> None:
        self._apply()
        backup = next(self.backup.glob("before-035-036-*.db"))
        before = os.stat(self.db).st_ino
        restored = restore_from_backup(self.db, backup)
        self.assertEqual(restored["status"], "ready")
        self.assertTrue(restored["same_file_index"])
        self.assertEqual(os.stat(self.db).st_ino, before)
        conn = sqlite3.connect(self.db)
        self.assertEqual(conn.execute("SELECT surface FROM claims").fetchone()[0], "keep")
        conn.close()


if __name__ == "__main__":
    unittest.main()
