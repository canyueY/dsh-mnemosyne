# -*- coding: utf-8 -*-
"""Authorization stays the same when the audit record cannot be stored."""

from __future__ import annotations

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


class AccessAuditReadOnlyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.normal = build_context(data_dir=self.tmp.name, token="node-token")
        register_agent(self.normal.db, agent_id="agent:revoked-demo", display_name="demo")
        issued = issue_grant(
            self.normal.db,
            "agent:revoked-demo",
            permissions=["memory.read"],
            banks=["personal"],
        )
        self.token = issued["agent_token"]
        revoke_grant(self.normal.db, "agent:revoked-demo", reason="demo")
        self.before_audit = self._audit_count(self.normal.db)

    def tearDown(self) -> None:
        self.normal.db.close()
        self.tmp.cleanup()

    def _audit_count(self, db) -> int:
        with db.exclusive() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM agent_audit").fetchone()[0])

    def test_normal_deny_records_revoked_and_keeps_the_reason(self) -> None:
        with self.assertRaises(AgentAccessError) as raised:
            require_agent_access(
                self.normal.db,
                "agent:revoked-demo",
                self.token,
                permission="memory.read",
                resource="evidences.get",
            )
        self.assertEqual(raised.exception.code, "revoked")
        self.assertGreater(self._audit_count(self.normal.db), self.before_audit)
        client = TestClient(self.normal.app)
        response = client.get(
            "/api/v1/evidences/evd_secret",
            headers={"X-Agent-Id": "agent:revoked-demo", "X-Agent-Token": self.token},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"]["code"], "revoked")
        self.assertNotIn("evd_secret", response.text)

    def test_read_only_returns_revoked_without_an_audit_write(self) -> None:
        safe = build_context(data_dir=self.tmp.name, token="node-token", startup_read_only=True)
        try:
            before = self._audit_count(safe.db)
            with self.assertRaises(AgentAccessError) as raised:
                require_agent_access(
                    safe.db,
                    "agent:revoked-demo",
                    self.token,
                    permission="memory.read",
                    resource="evidences.get",
                )
            self.assertEqual(raised.exception.code, "revoked")
            self.assertEqual(self._audit_count(safe.db), before)
            client = TestClient(safe.app)
            response = client.get(
                "/api/v1/evidences/evd_secret",
                headers={"X-Agent-Id": "agent:revoked-demo", "X-Agent-Token": self.token},
            )
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["detail"]["code"], "revoked")
            self.assertNotIn("write_forbidden", response.text)
            self.assertNotIn("evd_secret", response.text)
        finally:
            safe.db.close()

    def test_audit_failure_does_not_allow_the_request(self) -> None:
        with patch("cognitive_memory.identity.grants.audit", side_effect=RuntimeError("disk")):
            with self.assertRaises(AgentAccessError) as raised:
                require_agent_access(
                    self.normal.db,
                    "agent:revoked-demo",
                    self.token,
                    permission="memory.read",
                )
        self.assertEqual(raised.exception.code, "revoked")

    def test_allow_audit_failure_does_not_return_the_grant(self) -> None:
        register_agent(self.normal.db, agent_id="agent:live-demo", display_name="live")
        issued = issue_grant(
            self.normal.db,
            "agent:live-demo",
            permissions=["memory.read"],
            banks=["personal"],
        )
        with patch("cognitive_memory.identity.grants.audit", side_effect=RuntimeError("disk")):
            with self.assertRaises(RuntimeError):
                require_agent_access(
                    self.normal.db,
                    "agent:live-demo",
                    issued["agent_token"],
                    permission="memory.read",
                )


class ShallowControlTests(unittest.TestCase):
    def test_failure_pauses_the_next_shallow_batch(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        ctx = build_context(data_dir=tmp.name, token="node-token")
        try:
            with patch("cognitive_memory.memory.shallow.maintain", side_effect=RuntimeError("stop")):
                first = ctx.runtime.run_shallow_once()
                second = ctx.runtime.run_shallow_once()
            self.assertTrue(first["paused"])
            self.assertEqual(second["skipped"], "paused")
        finally:
            ctx.db.close()
            tmp.cleanup()

    def test_disabled_shallow_does_not_call_maintain(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        ctx = build_context(data_dir=tmp.name, token="node-token")
        try:
            with patch.dict("os.environ", {"DSH_MEMORY_SHALLOW": "0"}):
                with patch("cognitive_memory.memory.shallow.maintain", side_effect=AssertionError("called")):
                    result = ctx.runtime.run_shallow_once()
            self.assertEqual(result["skipped"], "disabled")
        finally:
            ctx.db.close()
            tmp.cleanup()
