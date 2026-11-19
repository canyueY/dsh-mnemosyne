# -*- coding: utf-8 -*-
"""037-only migration isolation. Uses disposable databases, never the live file."""
from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.storage.db import Database
from cognitive_memory.storage.isolated_037 import (
    INDEX_SQL,
    IsolatedMigrationError,
    apply_recorded_index,
    rollback_recorded_index,
)
from cognitive_memory.storage.migrations import MIGRATIONS, apply_migrations
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    ProductionMigrationForbidden,
    file_identity,
    refuse_live_production,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "apply_037_only.py"
PREFIX = [
    mid for mid, _sql in MIGRATIONS[: [mid for mid, _sql in MIGRATIONS].index("034_tms_home_bank_grant_revision") + 1]
]


def _seed(path: Path) -> dict:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    conn.executemany(
        "INSERT INTO schema_migrations(id, applied_at) VALUES (?, '2020-01-01T00:00:00Z')",
        [(mid,) for mid in PREFIX],
    )
    conn.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, recorded_at TEXT NOT NULL)")
    conn.execute("INSERT INTO events(event_id, recorded_at) VALUES ('e1', '2020-01-01T00:00:00Z')")
    conn.commit()
    conn.close()
    return file_identity(path)


class IsolationTests(unittest.TestCase):
    def test_apply_and_repeat_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            first = apply_recorded_index(path, expected)
            self.assertEqual(first["outcome"], "applied")
            self.assertTrue(first["committed"])
            expected = file_identity(path)
            second = apply_recorded_index(path, expected)
            self.assertEqual(second["outcome"], "already_applied")
            self.assertFalse(second["wrote"])
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 1)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
            ).fetchone()[0], 1)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id LIKE '035%' OR id LIKE '036%'"
            ).fetchone())
            conn.close()
            expected = file_identity(path)
            rolled = rollback_recorded_index(path, expected)
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertTrue(rolled["committed"])
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='037_events_recorded_index'"
            ).fetchone())
            conn.close()

    def test_identity_mismatch_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            expected = dict(expected)
            expected["size"] += 1
            with self.assertRaises(IsolatedMigrationError) as caught:
                apply_recorded_index(path, expected)
            self.assertFalse(caught.exception.committed)
            self.assertEqual(str(caught.exception), "identity_mismatch")
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            conn.close()

    def test_index_without_record_is_not_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            conn = sqlite3.connect(path)
            conn.execute(INDEX_SQL)
            conn.commit()
            conn.close()
            expected = file_identity(path)
            with self.assertRaises(IsolatedMigrationError) as caught:
                apply_recorded_index(path, expected)
            self.assertEqual(str(caught.exception), "index_without_migration_record")
            self.assertFalse(caught.exception.committed)
            conn = sqlite3.connect(path)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='037_events_recorded_index'"
            ).fetchone())
            conn.close()

    def test_record_without_index_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            conn = sqlite3.connect(path)
            conn.execute(
                "INSERT INTO schema_migrations(id, applied_at) VALUES ('037_events_recorded_index', '2020-01-01T00:00:00Z')"
            )
            conn.commit()
            conn.close()
            expected = file_identity(path)
            with self.assertRaises(IsolatedMigrationError) as caught:
                apply_recorded_index(path, expected)
            self.assertEqual(str(caught.exception), "migration_record_without_index")
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            conn.close()

    def test_migration_row_failure_rolls_back_the_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            conn = sqlite3.connect(path)
            conn.execute(
                """
                CREATE TRIGGER abort_037 BEFORE INSERT ON schema_migrations
                WHEN NEW.id = '037_events_recorded_index'
                BEGIN
                  SELECT RAISE(ABORT, 'migration_record_rejected');
                END
                """
            )
            conn.commit()
            conn.close()
            expected = file_identity(path)
            with self.assertRaises(IsolatedMigrationError) as caught:
                apply_recorded_index(path, expected)
            self.assertFalse(caught.exception.committed)
            self.assertIn("migration_record_rejected", str(caught.exception))
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='037_events_recorded_index'"
            ).fetchone())
            conn.close()

    def test_lock_conflict_does_not_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            holder = sqlite3.connect(path)
            holder.execute("BEGIN IMMEDIATE")
            try:
                with self.assertRaises(IsolatedMigrationError) as caught:
                    apply_recorded_index(path, expected, busy_timeout_ms=200)
                self.assertFalse(caught.exception.committed)
                self.assertFalse(caught.exception.durable["has_index"])
                self.assertFalse(caught.exception.durable["has_migration"])
            finally:
                holder.rollback()
                holder.close()

    def test_035_present_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            conn = sqlite3.connect(path)
            conn.execute(
                "INSERT INTO schema_migrations(id, applied_at) VALUES ('035_cross_bank_dependency', '2020-01-01T00:00:00Z')"
            )
            conn.commit()
            conn.close()
            expected = file_identity(path)
            with self.assertRaises(IsolatedMigrationError) as caught:
                apply_recorded_index(path, expected)
            self.assertEqual(str(caught.exception), "forbidden_schema_present")

    def test_executor_source_does_not_call_apply_migrations(self) -> None:
        source = (ROOT / "src" / "cognitive_memory" / "storage" / "isolated_037.py").read_text(encoding="utf-8")
        self.assertNotIn("apply_migrations(", source)
        self.assertNotIn("INSERT OR IGNORE", source)
        self.assertNotIn("IF NOT EXISTS", source)
        self.assertIn(INDEX_SQL, source)

    def test_live_path_is_refused_before_connect(self) -> None:
        with self.assertRaises(ProductionMigrationForbidden):
            refuse_live_production(LIVE_PATH)
        with self.assertRaises(ProductionMigrationForbidden):
            Database(LIVE_PATH)

    def test_apply_migrations_refuses_a_production_shaped_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            _seed(path)
            conn = sqlite3.connect(path)
            conn.execute(
                "INSERT INTO schema_migrations(id, applied_at) VALUES ('033_scenario_membership_object_index', '2020-01-01T00:00:00Z')"
            )
            conn.commit()
            with self.assertRaises(ProductionMigrationForbidden):
                apply_migrations(conn)
            conn.close()
            conn = sqlite3.connect(path)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='035_cross_bank_dependency'"
            ).fetchone())
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='036_execution_context_and_cursor'"
            ).fetchone())
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            conn.close()

    def test_full_migrator_does_not_append_038_to_an_existing_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            _seed(path)
            conn = sqlite3.connect(path)
            conn.executemany(
                "INSERT INTO schema_migrations(id, applied_at) VALUES (?, '2020-01-01T00:00:00Z')",
                [
                    ("033_scenario_membership_object_index",),
                    ("035_cross_bank_dependency",),
                    ("036_execution_context_and_cursor",),
                    ("037_events_recorded_index",),
                ],
            )
            conn.commit()
            with self.assertRaises(ProductionMigrationForbidden) as caught:
                apply_migrations(conn)
            self.assertIn("schema_038_not_in_full_migrator", str(caught.exception))
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='038_cbcc_relationships_and_journal'"
            ).fetchone())
            conn.close()

    def test_isolated_038_applies_on_a_copy_and_refuses_the_live_file(self) -> None:
        from cognitive_memory.storage.isolated_038 import STEP, apply_038

        with self.assertRaises(ProductionMigrationForbidden):
            apply_038(LIVE_PATH)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            _seed(path)
            conn = sqlite3.connect(path)
            conn.executemany(
                "INSERT OR IGNORE INTO schema_migrations(id, applied_at) VALUES (?, '2020-01-01T00:00:00Z')",
                [
                    ("033_scenario_membership_object_index",),
                    ("035_cross_bank_dependency",),
                    ("036_execution_context_and_cursor",),
                    ("037_events_recorded_index",),
                ],
            )
            conn.commit()
            conn.close()
            result = apply_038(path)
            self.assertEqual(result["status"], "applied")
            conn = sqlite3.connect(path)
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id=?",
                (STEP,),
            ).fetchone())
            self.assertIsNotNone(conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='cbcc_semantic_link'"
            ).fetchone())
            conn.close()

    def test_apply_migrations_refuses_a_marked_live_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            _seed(path)
            conn = sqlite3.connect(path)
            import cognitive_memory.storage.production_guard as guard

            original = guard.is_live_production
            guard.is_live_production = lambda _path: True
            try:
                with self.assertRaises(ProductionMigrationForbidden):
                    apply_migrations(conn)
            finally:
                guard.is_live_production = original
                conn.close()
            conn = sqlite3.connect(path)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id='035_cross_bank_dependency'"
            ).fetchone())
            conn.close()

    def test_cli_rejects_unknown_argument_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            proc = subprocess.run(
                [
                    sys.executable, str(SCRIPT),
                    "--db", str(path),
                    "--expect-volume", expected["volume_serial"],
                    "--expect-file-index", str(expected["file_index"]),
                    "--expect-size", str(expected["size"]),
                    "--migration", "035_cross_bank_dependency",
                ],
                cwd=str(ROOT),
                env={**dict(**{k: v for k, v in __import__("os").environ.items() if not k.startswith("DSH_MEMORY")}), "PYTHONPATH": str(ROOT / "src")},
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            conn = sqlite3.connect(path)
            self.assertEqual(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'"
            ).fetchone()[0], 0)
            self.assertIsNone(conn.execute(
                "SELECT 1 FROM schema_migrations WHERE id LIKE '035%'"
            ).fetchone())
            conn.close()

    def test_cli_applies_only_037(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "memory.db"
            expected = _seed(path)
            proc = subprocess.run(
                [
                    sys.executable, str(SCRIPT),
                    "--db", str(path),
                    "--expect-volume", expected["volume_serial"],
                    "--expect-file-index", str(expected["file_index"]),
                    "--expect-size", str(expected["size"]),
                ],
                cwd=str(ROOT),
                env={**{k: v for k, v in __import__("os").environ.items() if not k.startswith("DSH_MEMORY")}, "PYTHONPATH": str(ROOT / "src")},
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["outcome"], "applied")
            self.assertTrue(payload["committed"])


if __name__ == "__main__":
    unittest.main()
