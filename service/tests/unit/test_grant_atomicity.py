# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import unittest

for _key in list(os.environ):
    if _key.startswith("DSH_MEMORY"):
        os.environ.pop(_key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity import (
    AgentAccessError,
    issue_grant,
    list_audit,
    list_grants,
    register_agent,
    revoke_grant,
)
from cognitive_memory.identity.grants import get_active_grant
from cognitive_memory.storage.db import Database


def _trigger(db, name: str) -> None:
    conn = db.connect()
    conn.execute(f"DROP TRIGGER IF EXISTS {name}")
    conn.execute(
        f"CREATE TRIGGER {name} BEFORE INSERT ON agent_audit "
        "BEGIN SELECT RAISE(ABORT, 'audit_fail'); END"
    )
    conn.commit()


def _drop(db, name: str) -> None:
    conn = db.connect()
    conn.execute(f"DROP TRIGGER IF EXISTS {name}")
    conn.commit()


class GrantAtomicityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        register_agent(self.db, agent_id="agent:atom", display_name="atom")

    def tearDown(self) -> None:
        _drop(self.db, "s2_audit_fail")
        self.ctx.db.close()
        self.tmp.cleanup()

    def test_missing_banks_leave_no_grant(self) -> None:
        for banks in (None, [], [""], ["personal", "personal"], ["missing-bank"], "personal"):
            with self.subTest(banks=banks):
                with self.assertRaises(AgentAccessError) as caught:
                    issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=banks)
                self.assertEqual(caught.exception.code, "bank_rejected")
                self.assertNotIn("personal", str(caught.exception))
                self.assertNotIn("missing-bank", str(caught.exception))
        self.assertIsNone(get_active_grant(self.db, "agent:atom"))

    def test_unknown_permission_rejected(self) -> None:
        with self.assertRaises(AgentAccessError) as caught:
            issue_grant(
                self.db,
                "agent:atom",
                permissions=["identity.grant.issue"],
                banks=["personal"],
            )
        self.assertEqual(caught.exception.code, "permission_rejected")
        self.assertIsNone(get_active_grant(self.db, "agent:atom"))

    def test_issue_and_audit_commit_together(self) -> None:
        issued = issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=["personal"])
        grant_id = issued["grant"]["id"]
        rows = list_grants(self.db, agent_id="agent:atom")
        self.assertEqual(rows[0]["id"], grant_id)
        self.assertEqual(rows[0]["revision"], 1)
        audits = [row for row in list_audit(self.db, agent_id="agent:atom") if row["action"] == "issue_grant"]
        self.assertEqual(audits[0]["detail"]["grant_id"], grant_id)

    def test_audit_failure_rolls_back_grant_and_revision(self) -> None:
        first = issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=["personal"])
        _trigger(self.db, "s2_audit_fail")
        with self.assertRaises(sqlite3.IntegrityError):
            issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=["personal"])
        _drop(self.db, "s2_audit_fail")
        active = get_active_grant(self.db, "agent:atom")
        self.assertEqual(active.id, first["grant"]["id"])
        self.assertEqual(active.revision, 1)
        self.assertEqual(len(list_grants(self.db, agent_id="agent:atom")), 1)

    def test_revoke_audit_failure_keeps_grant_active(self) -> None:
        issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=["personal"])
        _trigger(self.db, "s2_audit_fail")
        with self.assertRaises(sqlite3.IntegrityError):
            revoke_grant(self.db, "agent:atom", reason="fail")
        _drop(self.db, "s2_audit_fail")
        active = get_active_grant(self.db, "agent:atom")
        self.assertIsNotNone(active)
        self.assertEqual(active.revision, 1)
        revoked = revoke_grant(self.db, "agent:atom", reason="ok")
        self.assertTrue(revoked["ok"])
        self.assertEqual(get_active_grant(self.db, "agent:atom"), None)
        self.assertEqual(list_grants(self.db, agent_id="agent:atom")[0]["revision"], 2)

    def test_repeat_revoke_does_not_bump_revision(self) -> None:
        issue_grant(self.db, "agent:atom", permissions=["memory.read"], banks=["personal"])
        self.assertTrue(revoke_grant(self.db, "agent:atom", reason="once")["ok"])
        again = revoke_grant(self.db, "agent:atom", reason="twice")
        self.assertFalse(again["ok"])
        self.assertEqual(list_grants(self.db, agent_id="agent:atom")[0]["revision"], 2)

    def test_concurrent_issue_leaves_one_active_grant(self) -> None:
        path = self.ctx.paths["db"]
        start = threading.Barrier(2)

        def once() -> None:
            db = Database(path)
            try:
                start.wait(5)
                issue_grant(db, "agent:atom", permissions=["memory.read"], banks=["personal"])
            finally:
                db.close()

        first = threading.Thread(target=once)
        second = threading.Thread(target=once)
        first.start()
        second.start()
        first.join(10)
        second.join(10)
        rows = list_grants(self.db, agent_id="agent:atom")
        self.assertEqual(sum(1 for row in rows if row["active"]), 1)

    def test_register_audit_failure_rolls_back_principal(self) -> None:
        _trigger(self.db, "s2_audit_fail")
        with self.assertRaises(sqlite3.IntegrityError):
            register_agent(self.db, agent_id="agent:new", display_name="new")
        _drop(self.db, "s2_audit_fail")
        from cognitive_memory.identity import get_principal

        self.assertIsNone(get_principal(self.db, "agent:new"))
