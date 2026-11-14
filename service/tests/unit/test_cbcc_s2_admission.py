# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _key in list(os.environ):
    if _key.startswith("DSH_MEMORY"):
        os.environ.pop(_key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.bootstrap_bank import PAYLOAD_SHA256, PRODUCTION_DB, BootstrapError, file_sha256, git_head
from cognitive_memory.cbcc_admission import (
    admission_state,
    apply_admitted,
    generate_trust,
    logical_fingerprint,
    sign_payload,
)
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.storage.write_profile import REQUIRED_CAPABILITIES, WHITELIST_VERSION

SERVICE = Path(__file__).resolve().parents[2]
PY = sys.executable
BANK = "cbcc-s2-isolation-20261114T080000Z"
UNCOMMITTED = {
    "before_begin",
    "after_lock",
    "after_bank",
    "after_evidence",
    "after_audit",
    "before_receipt",
    "after_receipt",
    "before_commit",
    "during_commit",
}


def _stamp(offset_minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=offset_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


class AdmissionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.paths["db"]
        register_agent(self.ctx.db, agent_id="agent:s2-admit-owner", display_name="s2-admit-owner")
        self.ctx.db.close()
        self.public = self.root / "trust.pub"
        self.secret = self.root / "trust.sec"
        self.ledger = self.root / "consumed.log"
        self.backup = self.root / "backup.bin"
        self.backup.write_bytes(b"cbcc-admission-backup")
        generate_trust(self.public, self.secret, scope="production")
        self._write_bundle()

    def tearDown(self) -> None:
        self.secret.unlink(missing_ok=True)
        self.tmp.cleanup()

    def _write_bundle(self, **manifest_overrides) -> None:
        conn = sqlite3.connect(self.db)
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        fingerprint = logical_fingerprint(conn)
        conn.close()
        from cognitive_memory.bootstrap_bank import file_identity

        volume, index = file_identity(self.db)
        manifest = {
            "schema_version": 1,
            "operation": "cbcc_s2_test_bank_bootstrap",
            "request_id": "s2-admission-request",
            "target_environment": "production",
            "expected_database_fingerprint": file_sha256(self.db),
            "expected_migration_ids": migrations,
            "expected_code_commit": git_head(),
            "bank_id": BANK,
            "bank_name": "CBCC S2 isolation",
            "purpose": "cbcc_s2_isolation_test",
            "owner_principal_id": "agent:s2-admit-owner",
            "allowed_test_permissions": ["memory.read"],
            "test_data": {
                "synthetic_only": True,
                "source": "synthetic_cbcc_s2_fixture",
                "payload_sha256": PAYLOAD_SHA256,
                "evidence_count": 1,
            },
            "expires_at": _stamp(120),
            "approval": {"required": True, "approval_reference": "not-the-permit"},
        }
        manifest.update(manifest_overrides)
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        common = {
            "schema_version": 1,
            "target_environment": manifest["target_environment"],
            "bank_id": manifest["bank_id"],
            "owner_principal_id": manifest["owner_principal_id"],
            "evidence_payload_sha256": PAYLOAD_SHA256,
            "database_identity": {"volume": volume, "file_index": index},
            "logical_fingerprint": fingerprint,
            "migration_ids": migrations,
            "code_commit": manifest["expected_code_commit"],
            "window_start": _stamp(-5),
            "window_end": _stamp(90),
            "allowed_writes": ["agent_audit", "evidences", "memory_banks"],
            "forbidden_writes": ["agent_grants", "claims", "events", "memories", "outbox", "tms_beliefs"],
        }
        approval = {
            **common,
            "kind": "operation_approval",
            "approval_id": "cappr_admission0001",
            "bank_name": manifest["bank_name"],
            "backup_sha256": file_sha256(self.backup),
            "recovery": "stop_inspect_manual",
            "rollback": "no_overwrite",
        }
        permit = {
            **{key: value for key, value in common.items() if key != "forbidden_writes"},
            "kind": "execution_permit",
            "permit_id": "cpermit_admission0001",
            "approval_id": "cappr_admission0001",
            "manifest_sha256": file_sha256(self.manifest),
            "expected_delta": {"memory_banks": 1, "evidences": 1, "agent_audit": 2, "agent_grants": 0},
        }
        self.approval = self.root / "approval.json"
        self.permit = self.root / "permit.json"
        self.approval.write_text(json.dumps(sign_payload(approval, self.secret)), encoding="utf-8")
        self.permit.write_text(json.dumps(sign_payload(permit, self.secret)), encoding="utf-8")

    def _apply(self):
        return apply_admitted(
            self.db, self.manifest, self.approval, self.permit, self.public, self.backup, self.ledger
        )

    def _state(self) -> dict:
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        return admission_state(self.db, manifest, "cpermit_admission0001")

    def test_signed_permit_applies_once_and_replay_stops(self) -> None:
        result = self._apply()
        state = self._state()
        self.assertTrue(state["complete"])
        self.assertEqual(state["integrity"], "ok")
        self.assertIn("cpermit_admission0001", self.ledger.read_text(encoding="utf-8"))
        conn = sqlite3.connect(self.db)
        validation = conn.execute(
            "SELECT validation_state FROM evidences WHERE id=?",
            (result["evidence_id"],),
        ).fetchone()[0]
        grants = conn.execute("SELECT COUNT(*) FROM agent_grants WHERE banks_json LIKE ?", (f"%{BANK}%",)).fetchone()[0]
        conn.close()
        self.assertEqual(validation, "unverified")
        self.assertEqual(grants, 0)
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "permit_consumed")
        self.assertTrue(self._state()["complete"])

    def test_manifest_boolean_and_bad_signatures_do_not_authorize(self) -> None:
        self.permit.write_text(self.permit.read_text(encoding="utf-8").replace("Ed25519", "none"), encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "signature_invalid")
        self.assertTrue(self._state()["empty"])
        os.remove(self.permit)
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "permit_invalid")

    def test_tamper_expiry_commit_and_fingerprint(self) -> None:
        self.manifest.write_text(self.manifest.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "manifest_mismatch")
        self._write_bundle(expected_code_commit="0" * 40)
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "commit_mismatch")
        self._write_bundle()
        signed = json.loads(self.approval.read_text(encoding="utf-8"))
        signed["payload"]["window_end"] = _stamp(-1)
        self.approval.write_text(json.dumps(signed), encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "signature_invalid")
        self._write_bundle()
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at) VALUES ('aaud_extra', 'agent:s2-admit-owner', 'noise', '', 'ok', '{}', '2026-11-14T00:00:00Z')"
        )
        conn.commit()
        conn.close()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "fingerprint_mismatch")
        self.assertTrue(self._state()["empty"])

    def test_owner_grant_bank_and_scope(self) -> None:
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        issue_grant(self.ctx.db, "agent:s2-admit-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=600)
        self.ctx.db.close()
        self._write_bundle()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "owner_forbidden")
        disposable = self.root / "disp.pub"
        secret = self.root / "disp.sec"
        generate_trust(disposable, secret, scope="disposable")
        with self.assertRaises(BootstrapError) as caught:
            sign_payload({"schema_version": 1, "kind": "operation_approval", "target_environment": "production"}, secret)
        self.assertEqual(caught.exception.code, "trust_scope_mismatch")
        secret.unlink()

    def test_production_file_refused_and_audit_failure_rolls_back(self) -> None:
        with self.assertRaises(BootstrapError) as caught:
            apply_admitted(PRODUCTION_DB, self.manifest, self.approval, self.permit, self.public, self.backup, self.ledger)
        self.assertEqual(caught.exception.code, "production_database_refused")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "CREATE TRIGGER s2_admit_audit BEFORE INSERT ON agent_audit "
            "BEGIN SELECT RAISE(ABORT, 'audit_fail'); END"
        )
        conn.commit()
        conn.close()
        self._write_bundle()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "bootstrap_failed")
        self.assertTrue(self._state()["empty"])

    def test_locked_database(self) -> None:
        held = sqlite3.connect(self.db)
        held.execute("BEGIN IMMEDIATE")
        try:
            with self.assertRaises(BootstrapError) as caught:
                self._apply()
            self.assertEqual(caught.exception.code, "database_locked")
        finally:
            held.rollback()
            held.close()
        self.assertTrue(self._state()["empty"])

    def test_subprocess_crashes_leave_a_consistent_database(self) -> None:
        points = [
            "before_begin",
            "after_lock",
            "after_bank",
            "after_evidence",
            "after_audit",
            "before_receipt",
            "after_receipt",
            "before_commit",
            "during_commit",
            "after_commit",
            "before_verify",
            "after_verify",
        ]
        for point in points:
            with self.subTest(point=point):
                self._fresh()
                code = self._child({"CBCC_S2_CRASH_AT": point})
                self.assertEqual(code, 91)
                state = self._state()
                self.assertEqual(state["integrity"], "ok")
                if point in UNCOMMITTED:
                    self.assertTrue(state["empty"])
                else:
                    self.assertTrue(state["complete"])
                    self.assertFalse(self.ledger.exists())
                    replay = self._child({})
                    self.assertEqual(replay, 2)
                    self.assertTrue(self._state()["complete"])

    def test_parent_kills_child_after_evidence_insert(self) -> None:
        self._fresh()
        marker = self.root / "hold.txt"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env["CBCC_S2_CRASH_HOLD"] = "after_evidence"
        env["CBCC_S2_CRASH_MARKER"] = str(marker)
        proc = subprocess.Popen([PY, str(SERVICE / "scripts" / "cbcc_s2_admit.py"), *self._argv()], env=env)
        deadline = time.time() + 20
        while time.time() < deadline and not marker.exists():
            self.assertIsNone(proc.poll())
            time.sleep(0.05)
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, text=True)
        proc.wait(timeout=10)
        state = self._state()
        self.assertEqual(state["integrity"], "ok")
        self.assertTrue(state["empty"])

    def test_manifest_replaced_after_lock_is_rejected(self) -> None:
        self._fresh()
        ready = self.root / "ready.txt"
        flag = self.root / "flag.txt"
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env["CBCC_S2_GATE"] = "before_recheck"
        env["CBCC_S2_GATE_READY"] = str(ready)
        env["CBCC_S2_GATE_FLAG"] = str(flag)
        proc = subprocess.Popen([PY, str(SERVICE / "scripts" / "cbcc_s2_admit.py"), *self._argv()], env=env, stdout=subprocess.PIPE)
        deadline = time.time() + 20
        while time.time() < deadline and not ready.exists():
            time.sleep(0.05)
        self.manifest.write_text(self.manifest.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        flag.write_text("go", encoding="utf-8")
        out, _ = proc.communicate(timeout=20)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(out.decode("utf-8"))["code"], "manifest_mismatch")
        self.assertTrue(self._state()["empty"])

    def test_whitelist_unchanged(self) -> None:
        self.assertEqual(WHITELIST_VERSION, 1)
        self.assertEqual(len(REQUIRED_CAPABILITIES), 4)

    def _fresh(self) -> None:
        data = self.root / "data"
        if data.exists():
            for child in data.glob("memory.db*"):
                child.unlink()
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.paths["db"]
        register_agent(self.ctx.db, agent_id="agent:s2-admit-owner", display_name="s2-admit-owner")
        self.ctx.db.close()
        if self.ledger.exists():
            self.ledger.unlink()
        self._write_bundle()

    def _argv(self) -> list[str]:
        return [
            "apply",
            "--database", str(self.db),
            "--manifest", str(self.manifest),
            "--approval", str(self.approval),
            "--permit", str(self.permit),
            "--trust-public", str(self.public),
            "--backup", str(self.backup),
            "--ledger", str(self.ledger),
        ]

    def _child(self, extra: dict[str, str]) -> int:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env.update(extra)
        marker = self.root / "crash.txt"
        if marker.exists():
            marker.unlink()
        env["CBCC_S2_CRASH_MARKER"] = str(marker)
        completed = subprocess.run(
            [PY, str(SERVICE / "scripts" / "cbcc_s2_admit.py"), *self._argv()],
            env=env,
            cwd=str(SERVICE),
            capture_output=True,
            text=True,
        )
        return completed.returncode
