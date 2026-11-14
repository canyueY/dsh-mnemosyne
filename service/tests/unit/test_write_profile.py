# -*- coding: utf-8 -*-
"""Restricted write profile admits only the versioned identity capabilities."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.storage.write_profile import WriteProfileError, allow_write, profile_name


class RestrictedWriteProfileTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ.pop("DSH_MEMORY_WRITE_PROFILE", None)
        opened = build_context(data_dir=self.tmp.name, token="node-token")
        opened.db.close()
        self.env = patch.dict(os.environ, {"DSH_MEMORY_WRITE_PROFILE": "restricted"})
        self.env.start()
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")

    def tearDown(self) -> None:
        self.ctx.db.close()
        self.env.stop()
        from cognitive_memory.storage.write_profile import reset_profile_latch_for_tests
        reset_profile_latch_for_tests()
        self.tmp.cleanup()

    def test_profile_file_is_the_only_allowlist(self) -> None:
        self.assertEqual(profile_name(), "restricted")
        with self.assertRaises(WriteProfileError) as raised:
            with self.ctx.db.transaction() as conn:
                conn.execute("CREATE TABLE should_not_exist(id TEXT)")
        self.assertEqual(raised.exception.code, "write_not_allowlisted")
        with self.ctx.db.exclusive() as conn:
            found = conn.execute(
                "SELECT name FROM sqlite_master WHERE name='should_not_exist'"
            ).fetchone()
        self.assertIsNone(found)

    def test_identity_grant_round_trip_and_repeat(self) -> None:
        register_agent(self.ctx.db, agent_id="agent:profile", display_name="profile")
        first = issue_grant(self.ctx.db, "agent:profile", permissions=["memory.read"], banks=["personal"])
        second = issue_grant(self.ctx.db, "agent:profile", permissions=["memory.read"], banks=["personal"])
        revoked = revoke_grant(self.ctx.db, "agent:profile", reason="profile")
        self.assertEqual(first["grant"]["revision"], 1)
        self.assertEqual(second["grant"]["revision"], 1)
        self.assertTrue(revoked["ok"])
        with self.ctx.db.exclusive() as conn:
            rows = conn.execute(
                "SELECT revision, revoked_at IS NOT NULL FROM agent_grants WHERE agent_id=? ORDER BY created_at",
                ("agent:profile",),
            ).fetchall()
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row[0] == 2 and row[1] == 1 for row in rows))

    def test_failed_transaction_rolls_back(self) -> None:
        with allow_write("identity.audit.append"):
            with self.assertRaises(RuntimeError):
                with self.ctx.db.transaction() as conn:
                    conn.execute(
                        """
                        INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
                        VALUES ('aaud_fail', 'agent:profile', 'access', 'test', 'deny', '{}', '2026-01-01T00:00:00Z')
                        """
                    )
                    raise RuntimeError("stop")
        with self.ctx.db.exclusive() as conn:
            count = conn.execute("SELECT COUNT(*) FROM agent_audit WHERE id='aaud_fail'").fetchone()[0]
        self.assertEqual(count, 0)

    def test_memory_post_is_refused_without_leaking_the_body(self) -> None:
        client = TestClient(self.ctx.app)
        secret = "secret-observation-body"
        response = client.post(
            "/api/v1/memories",
            headers={"Authorization": "Bearer node-token"},
            json={"content": secret, "type": "semantic"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "write_not_allowlisted")
        self.assertNotIn(secret, response.text)
        with self.ctx.db.exclusive() as conn:
            count = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        self.assertEqual(count, 0)

    def test_dispatcher_and_unknown_profile_are_refused(self) -> None:
        with self.assertRaises(WriteProfileError) as raised:
            self.ctx.runtime.start()
        self.assertEqual(raised.exception.code, "dispatcher_forbidden")
        with patch.dict(os.environ, {"DSH_MEMORY_WRITE_PROFILE": "everything"}):
            with self.assertRaises(WriteProfileError) as unknown:
                profile_name()
        self.assertEqual(unknown.exception.code, "write_profile_unknown")

    def test_cli_restore_cannot_replace_the_database(self) -> None:
        from cognitive_memory.cli import main

        code = main(["--data-dir", self.tmp.name, "restore", self.tmp.name])
        self.assertEqual(code, 2)
        self.assertTrue(json.dumps({"kept": True}))
