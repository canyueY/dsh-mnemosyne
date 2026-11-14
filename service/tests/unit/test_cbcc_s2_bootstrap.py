# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _key in list(os.environ):
    if _key.startswith("DSH_MEMORY"):
        os.environ.pop(_key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.bootstrap_bank import (
    PAYLOAD_SHA256,
    PRODUCTION_DB,
    BootstrapError,
    apply,
    file_sha256,
    git_head,
    inspect,
    plan,
    retire,
)
from cognitive_memory.identity import register_agent
from cognitive_memory.storage.write_profile import REQUIRED_CAPABILITIES, WHITELIST_VERSION


def _manifest(db: Path, owner: str, bank: str, **overrides) -> dict:
    conn = sqlite3.connect(db)
    migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
    conn.close()
    payload = {
        "schema_version": 1,
        "operation": "cbcc_s2_test_bank_bootstrap",
        "request_id": "s2-bootstrap-request",
        "target_environment": "disposable",
        "expected_database_fingerprint": file_sha256(db),
        "expected_migration_ids": migrations,
        "expected_code_commit": git_head(),
        "bank_id": bank,
        "bank_name": "CBCC S2 isolation",
        "purpose": "cbcc_s2_isolation_test",
        "owner_principal_id": owner,
        "allowed_test_permissions": ["memory.read"],
        "test_data": {
            "synthetic_only": True,
            "source": "synthetic_cbcc_s2_fixture",
            "payload_sha256": PAYLOAD_SHA256,
            "evidence_count": 1,
        },
        "expires_at": (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "approval": {"required": True, "approval_reference": "unit-test"},
    }
    payload.update(overrides)
    return payload


class BootstrapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.paths["db"]
        register_agent(self.ctx.db, agent_id="agent:s2-owner", display_name="s2-owner")
        self.bank = "cbcc-s2-isolation-20261114T000000Z"
        self.manifest_path = Path(self.tmp.name) / "manifest.json"

    def tearDown(self) -> None:
        self.ctx.db.close()
        self.tmp.cleanup()

    def _write(self, payload: dict | None = None) -> None:
        body = payload if payload is not None else _manifest(self.db, "agent:s2-owner", self.bank)
        self.manifest_path.write_text(json.dumps(body), encoding="utf-8")

    def test_apply_is_atomic_and_isolated(self) -> None:
        self._write()
        preview = plan(self.db, self.manifest_path)
        self.assertEqual(preview["grants"], 0)
        result = apply(self.db, self.manifest_path)
        seen = inspect(self.db, self.manifest_path)
        self.assertEqual(seen["lifecycle"], "INITIALIZED")
        self.assertEqual(seen["evidence_bank"], self.bank)
        self.assertEqual(seen["evidence_source"], "synthetic_cbcc_s2_fixture")
        self.assertEqual(seen["owner_principal_id"], "agent:s2-owner")
        conn = sqlite3.connect(self.db)
        personal = conn.execute(
            "SELECT COUNT(*) FROM evidences WHERE id=? AND bank_id='personal'",
            (result["evidence_id"],),
        ).fetchone()[0]
        grants = conn.execute("SELECT COUNT(*) FROM agent_grants WHERE banks_json LIKE ?", (f"%{self.bank}%",)).fetchone()[0]
        conn.close()
        self.assertEqual(personal, 0)
        self.assertEqual(grants, 0)
        conn = sqlite3.connect(self.db)
        security = json.loads(conn.execute(
            "SELECT security_json FROM evidences WHERE id=?",
            (result["evidence_id"],),
        ).fetchone()[0])
        conn.close()
        self.assertEqual(security["owner_id"], "agent:s2-owner")
        self.assertEqual(security["authorized_grants"], [f"bank:{self.bank}"])

    def test_repeat_apply_does_not_duplicate(self) -> None:
        self._write()
        apply(self.db, self.manifest_path)
        body = _manifest(self.db, "agent:s2-owner", self.bank)
        self._write(body)
        with self.assertRaises(BootstrapError) as caught:
            apply(self.db, self.manifest_path)
        self.assertEqual(caught.exception.code, "bank_exists")
        conn = sqlite3.connect(self.db)
        count = conn.execute("SELECT COUNT(*) FROM evidences WHERE bank_id=?", (self.bank,)).fetchone()[0]
        conn.close()
        self.assertEqual(count, 1)

    def test_rejections(self) -> None:
        cases = {
            "fingerprint_mismatch": {"expected_database_fingerprint": "0" * 64},
            "commit_mismatch": {"expected_code_commit": "0" * 40},
            "bank_refused": {"bank_id": "personal"},
            "owner_missing": {"owner_principal_id": "agent:missing"},
            "fixture_refused": {"test_data": {"synthetic_only": False, "source": "synthetic_cbcc_s2_fixture", "payload_sha256": PAYLOAD_SHA256, "evidence_count": 1}},
            "environment_refused": {"target_environment": "production"},
        }
        for code, override in cases.items():
            body = _manifest(self.db, "agent:s2-owner", self.bank)
            if code == "fixture_refused":
                body["test_data"] = override["test_data"]
            else:
                body.update(override)
            self._write(body)
            with self.subTest(code=code):
                with self.assertRaises(BootstrapError) as caught:
                    apply(self.db, self.manifest_path)
                self.assertEqual(caught.exception.code, code)
        conn = sqlite3.connect(self.db)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (self.bank,)).fetchone()[0], 0)
        conn.close()

    def test_user_owner_forbidden(self) -> None:
        conn = sqlite3.connect(self.db)
        user = conn.execute("SELECT id FROM identity_principals WHERE kind='user' LIMIT 1").fetchone()
        conn.close()
        self.assertIsNotNone(user)
        self._write(_manifest(self.db, user[0], self.bank))
        with self.assertRaises(BootstrapError) as caught:
            apply(self.db, self.manifest_path)
        self.assertEqual(caught.exception.code, "owner_forbidden")

    def test_audit_failure_rolls_back(self) -> None:
        self._write()
        conn = sqlite3.connect(self.db)
        conn.execute(
            "CREATE TRIGGER s2_boot_audit BEFORE INSERT ON agent_audit "
            "BEGIN SELECT RAISE(ABORT, 'audit_fail'); END"
        )
        conn.commit()
        conn.close()
        with self.assertRaises(BootstrapError) as caught:
            apply(self.db, self.manifest_path)
        self.assertEqual(caught.exception.code, "bootstrap_failed")
        conn = sqlite3.connect(self.db)
        banks = conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (self.bank,)).fetchone()[0]
        evidences = conn.execute("SELECT COUNT(*) FROM evidences WHERE bank_id=?", (self.bank,)).fetchone()[0]
        conn.execute("DROP TRIGGER s2_boot_audit")
        conn.commit()
        conn.close()
        self.assertEqual(banks, 0)
        self.assertEqual(evidences, 0)

    def test_production_path_and_hardlink_refused(self) -> None:
        self._write()
        with self.assertRaises(BootstrapError) as caught:
            apply(PRODUCTION_DB, self.manifest_path)
        self.assertEqual(caught.exception.code, "production_database_refused")
        link = Path(self.tmp.name) / "production-hardlink.db"
        if not link.exists():
            os.link(PRODUCTION_DB, link)
        before = PRODUCTION_DB.stat().st_mtime_ns
        with self.assertRaises(BootstrapError) as caught:
            apply(link, self.manifest_path)
        self.assertEqual(caught.exception.code, "production_database_refused")
        self.assertEqual(PRODUCTION_DB.stat().st_mtime_ns, before)
        link.unlink()

    def test_retire_blocks_on_active_grant_and_keeps_rows(self) -> None:
        self._write()
        apply(self.db, self.manifest_path)
        from cognitive_memory.identity import issue_grant, revoke_grant

        issued = issue_grant(self.ctx.db, "agent:s2-owner", permissions=["memory.read"], banks=[self.bank], expires_in_sec=600)
        with self.assertRaises(BootstrapError) as caught:
            retire(self.db, self.manifest_path)
        self.assertEqual(caught.exception.code, "active_grant_blocks_retire")
        revoke_grant(self.ctx.db, "agent:s2-owner", reason="unit")
        self.assertTrue(issued["ok"])
        retired = retire(self.db, self.manifest_path)
        self.assertEqual(retired["lifecycle"], "RETIRED")
        conn = sqlite3.connect(self.db)
        still = conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (self.bank,)).fetchone()[0]
        audits = conn.execute(
            "SELECT action FROM agent_audit WHERE resource=? ORDER BY created_at",
            (self.bank,),
        ).fetchall()
        conn.close()
        self.assertEqual(still, 1)
        self.assertEqual([row[0] for row in audits], ["cbcc_s2_bootstrap", "cbcc_s2_retire"])

    def test_owner_with_active_grant_is_forbidden(self) -> None:
        from cognitive_memory.identity import issue_grant

        issue_grant(self.ctx.db, "agent:s2-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=600)
        self._write()
        with self.assertRaises(BootstrapError) as caught:
            apply(self.db, self.manifest_path)
        self.assertEqual(caught.exception.code, "owner_forbidden")

    def test_locked_database_and_concurrent_apply_leave_one_bank(self) -> None:
        self._write()
        held = sqlite3.connect(self.db)
        held.execute("BEGIN IMMEDIATE")
        try:
            with self.assertRaises(BootstrapError) as caught:
                apply(self.db, self.manifest_path)
            self.assertEqual(caught.exception.code, "bootstrap_failed")
        finally:
            held.rollback()
            held.close()
        errors: list[str] = []

        def _run() -> None:
            try:
                apply(self.db, self.manifest_path)
            except BootstrapError as exc:
                errors.append(exc.code)

        threads = [threading.Thread(target=_run), threading.Thread(target=_run)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        conn = sqlite3.connect(self.db)
        banks = conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (self.bank,)).fetchone()[0]
        evidences = conn.execute("SELECT COUNT(*) FROM evidences WHERE bank_id=?", (self.bank,)).fetchone()[0]
        conn.close()
        self.assertEqual(banks, 1)
        self.assertEqual(evidences, 1)
        self.assertTrue(errors)
        self.assertTrue(set(errors) <= {"bank_exists", "fingerprint_mismatch", "bootstrap_failed"})

    def test_whitelist_unchanged(self) -> None:
        self.assertEqual(WHITELIST_VERSION, 1)
        self.assertEqual(
            REQUIRED_CAPABILITIES,
            frozenset({
                "identity.agent.register",
                "identity.grant.issue",
                "identity.grant.revoke",
                "identity.audit.append",
            }),
        )
