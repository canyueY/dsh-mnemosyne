"""038 owns CBCC relationship and journal tables on disposable databases."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cognitive_memory.bootstrap import build_context
from cognitive_memory.storage.db import Database
from cognitive_memory.storage.migrations import apply_migrations
from cognitive_memory.storage.startup_mode import StartupReadOnlyError


MIGRATION = "038_cbcc_relationships_and_journal"
TABLES = {"cbcc_semantic_link", "cbcc_conflict_case", "cbcc_propagation_journal"}


class CBCC038SchemaTests(unittest.TestCase):
    def test_fresh_database_has_versioned_tables_and_read_only_gate(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            ctx = build_context(data_dir=root, token="test-token")
            db = ctx.db
            path = db.path
            self.assertTrue(db.connect().execute(
                "SELECT 1 FROM schema_migrations WHERE id=?", (MIGRATION,)
            ).fetchone())
            present = {row[0] for row in db.connect().execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )}
            self.assertTrue(TABLES <= present)
            db.close()
            readonly = Database(Path(path), startup_read_only=True)
            try:
                self.assertEqual(readonly.ensure_schema(), [])
            finally:
                readonly.close()

    def test_read_only_startup_rejects_missing_038_ledger(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            ctx = build_context(data_dir=root, token="test-token")
            db = ctx.db
            path = db.path
            with db.transaction() as conn:
                conn.execute("DELETE FROM schema_migrations WHERE id=?", (MIGRATION,))
            db.close()
            readonly = Database(Path(path), startup_read_only=True)
            try:
                with self.assertRaisesRegex(StartupReadOnlyError, "schema_pending:" + MIGRATION):
                    readonly.ensure_schema()
            finally:
                readonly.close()

    def test_upgrade_preserves_existing_runtime_case_rows(self) -> None:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as root:
            ctx = build_context(data_dir=root, token="test-token")
            db = ctx.db
            with db.transaction() as conn:
                conn.execute(
                    "INSERT INTO cbcc_conflict_case VALUES ('case-existing', 'link-existing', 'open', "
                    "'needs_review', 'bank-a', 'keep', '2026-11-17T00:00:00Z')"
                )
                conn.execute("DELETE FROM schema_migrations WHERE id=?", (MIGRATION,))
            self.assertEqual(apply_migrations(db.connect()), [MIGRATION])
            row = db.connect().execute(
                "SELECT note FROM cbcc_conflict_case WHERE case_id='case-existing'"
            ).fetchone()
            self.assertEqual(row["note"], "keep")
            db.close()
