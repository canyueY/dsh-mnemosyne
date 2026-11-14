# -*- coding: utf-8 -*-
"""Final gate: no downgrade, no cache survival, no independent writer."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import (
    AgentAccessError,
    issue_grant,
    register_agent,
    require_agent_access,
    revoke_grant,
)
from cognitive_memory.main import main
from cognitive_memory.storage.paths import copy_memory_bank
from cognitive_memory.storage.write_profile import (
    WriteProfileError,
    allow_write,
    latch_profile,
    profile_name,
    reset_profile_latch_for_tests,
    verify_restricted_whitelist,
)


class FinalGateTests(unittest.TestCase):
    def setUp(self) -> None:
        reset_profile_latch_for_tests()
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
        reset_profile_latch_for_tests()
        self.tmp.cleanup()

    def test_restricted_latch_ignores_a_later_open_env(self) -> None:
        latch_profile("restricted")
        os.environ["DSH_MEMORY_WRITE_PROFILE"] = "open"
        self.assertEqual(profile_name(), "restricted")
        with self.assertRaises(WriteProfileError):
            with self.ctx.db.transaction() as conn:
                conn.execute("SELECT 1")

    def test_capability_context_does_not_leak(self) -> None:
        with allow_write("identity.audit.append"):
            with self.ctx.db.transaction() as conn:
                conn.execute("SELECT 1")
        with self.assertRaises(WriteProfileError) as raised:
            with self.ctx.db.transaction() as conn:
                conn.execute("SELECT 1")
        self.assertEqual(raised.exception.code, "write_not_allowlisted")

    def test_independent_connection_cannot_commit(self) -> None:
        other = sqlite3.connect(self.ctx.db.path, timeout=0.2)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                other.execute("UPDATE memory_banks SET description='bypass' WHERE id='personal'")
                other.commit()
        finally:
            other.close()
        with self.ctx.db.exclusive() as conn:
            description = conn.execute(
                "SELECT description FROM memory_banks WHERE id='personal'"
            ).fetchone()[0]
        self.assertNotEqual(description, "bypass")

    def test_revoked_grant_fails_the_same_token_immediately(self) -> None:
        register_agent(self.ctx.db, agent_id="agent:gate", display_name="gate")
        issued = issue_grant(
            self.ctx.db, "agent:gate", permissions=["memory.read"], banks=["personal"]
        )
        token = issued["agent_token"]
        require_agent_access(self.ctx.db, "agent:gate", token, permission="memory.read")
        client = TestClient(self.ctx.app)
        allowed = client.post(
            "/api/v1/memories/search",
            headers={"X-Agent-Id": "agent:gate", "X-Agent-Token": token},
            json={"query": "probe", "limit": 1},
        )
        self.assertEqual(allowed.status_code, 200)
        revoke_grant(self.ctx.db, "agent:gate", reason="gate")
        with self.assertRaises(AgentAccessError) as raised:
            require_agent_access(self.ctx.db, "agent:gate", token, permission="memory.read")
        self.assertEqual(raised.exception.code, "revoked")
        denied = client.post(
            "/api/v1/memories/search",
            headers={"X-Agent-Id": "agent:gate", "X-Agent-Token": token},
            json={"query": "probe", "limit": 1},
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["detail"]["code"], "revoked")
        self.assertNotIn("probe", denied.text)

    def test_file_replacement_is_refused(self) -> None:
        result = copy_memory_bank(self.tmp.name, self.tmp.name + "-dst")
        self.assertEqual(result["error"], "write_not_allowlisted")

    def test_incomplete_startup_intent_does_not_open_the_service(self) -> None:
        os.environ.pop("DSH_MEMORY_DATA_DIR", None)
        code = main(["--data-dir", "", "--startup-intent", "restricted"])
        self.assertEqual(code, 2)
        verified = verify_restricted_whitelist()
        self.assertEqual(verified["version"], 1)
        self.assertEqual(len(verified["allow"]), 4)
