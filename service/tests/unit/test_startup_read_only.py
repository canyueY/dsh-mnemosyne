# -*- coding: utf-8 -*-
"""Safe startup keeps the normal catalog refresh and refuses writes when enabled."""

from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.storage.db import Database
from cognitive_memory.storage.startup_mode import StartupReadOnlyError, rejection_for_request


class StartupReadOnlyTests(unittest.TestCase):
    def test_request_gate_uses_route_effects(self) -> None:
        self.assertIsNone(rejection_for_request("GET", "/api/v1/tms/belief/kn_1", {}))
        self.assertIsNone(rejection_for_request("POST", "/api/v1/memories/search", {}))
        self.assertEqual(
            rejection_for_request("GET", "/api/v1/cognition/health/probes", {"include_write_probe": "true"}),
            "write_probe_forbidden",
        )
        self.assertEqual(rejection_for_request("POST", "/api/v1/tms/propagate", {}), "write_forbidden")
        self.assertEqual(rejection_for_request("POST", "/api/v1/agents/check", {}), "write_forbidden")

    def test_normal_mode_still_refreshes_catalog(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ctx = build_context(data_dir=tmp, token="normal-token")
            try:
                with ctx.db.exclusive() as conn:
                    conn.execute("UPDATE memory_banks SET updated_at='2000-01-01T00:00:00Z'")
                    conn.execute("UPDATE identity_principals SET updated_at='2000-01-01T00:00:00Z'")
                    conn.commit()
            finally:
                ctx.db.close()
            again = build_context(data_dir=tmp, token="normal-token")
            try:
                with again.db.exclusive() as conn:
                    bank = conn.execute("SELECT updated_at FROM memory_banks WHERE id='personal'").fetchone()[0]
                    principal = conn.execute(
                        "SELECT updated_at FROM identity_principals WHERE id='local-node'"
                    ).fetchone()[0]
                self.assertNotEqual(bank, "2000-01-01T00:00:00Z")
                self.assertNotEqual(principal, "2000-01-01T00:00:00Z")
            finally:
                again.db.close()

    def test_safe_mode_preserves_catalog_and_refuses_dispatcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            seeded = build_context(data_dir=tmp, token="seed-token")
            seeded.db.close()
            db_path = Path(tmp) / "data" / "memory.db"
            writable = Database(db_path)
            writable.ensure_schema()
            with writable.exclusive() as conn:
                conn.execute("UPDATE memory_banks SET updated_at='2000-01-01T00:00:00Z'")
                conn.execute("UPDATE identity_principals SET updated_at='2000-01-01T00:00:00Z'")
                conn.commit()
                migrations = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
            writable.close()
            ctx = build_context(data_dir=tmp, token="safe-token", startup_read_only=True)
            try:
                self.assertTrue(ctx.startup_read_only)
                self.assertIsNone(ctx.runtime._thread)
                with self.assertRaises(StartupReadOnlyError) as raised:
                    ctx.runtime.start()
                self.assertEqual(raised.exception.code, "dispatcher_forbidden")
                self.assertFalse(any(thread.name == "cm-dispatcher" for thread in threading.enumerate()))
                with ctx.db.exclusive() as conn:
                    bank = conn.execute(
                        "SELECT name, description, updated_at FROM memory_banks WHERE id='personal'"
                    ).fetchone()
                    principal = conn.execute(
                        "SELECT display_name, updated_at FROM identity_principals WHERE id='local-node'"
                    ).fetchone()
                    after = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
                self.assertEqual(bank["updated_at"], "2000-01-01T00:00:00Z")
                self.assertEqual(bank["name"], "Personal")
                self.assertEqual(principal["updated_at"], "2000-01-01T00:00:00Z")
                self.assertEqual(after, migrations)
                client = TestClient(ctx.app)
                health = client.get("/api/v1/health", headers={"Authorization": "Bearer safe-token"})
                self.assertEqual(health.status_code, 200)
                self.assertTrue(health.json()["startup_read_only"])
                self.assertFalse(health.json()["dispatcher_started"])
                denied = client.post(
                    "/api/v1/tms/propagate",
                    headers={"Authorization": "Bearer safe-token"},
                    json={"seed_ids": ["clm_x"], "home_bank_id": "personal", "authz_revision": "1"},
                )
                self.assertEqual(denied.status_code, 403)
                self.assertEqual(denied.json()["code"], "startup_read_only")
                probe = client.get(
                    "/api/v1/cognition/health/probes?include_write_probe=true",
                    headers={"Authorization": "Bearer safe-token"},
                )
                self.assertEqual(probe.status_code, 403)
            finally:
                ctx.db.close()

    def test_safe_mode_does_not_migrate_a_partial_database(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data" / "memory.db"
            path.parent.mkdir()
            conn = __import__("sqlite3").connect(path)
            conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
            conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES ('001_core', '2000-01-01T00:00:00Z')")
            conn.execute("CREATE TABLE tms_beliefs (node_id TEXT PRIMARY KEY, status TEXT, reason_codes_json TEXT, updated_at TEXT)")
            conn.commit()
            conn.close()
            with self.assertRaises(StartupReadOnlyError) as raised:
                build_context(data_dir=tmp, token="safe-token", startup_read_only=True)
            self.assertTrue(raised.exception.code.startswith("schema_pending:"))
            check = __import__("sqlite3").connect(path)
            columns = [row[1] for row in check.execute("PRAGMA table_info(tms_beliefs)")]
            check.close()
            self.assertNotIn("home_bank_id", columns)


if __name__ == "__main__":
    unittest.main()
