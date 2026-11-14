# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _key in list(os.environ):
    if _key.startswith("DSH_MEMORY"):
        os.environ.pop(_key, None)
os.environ["CBCC_S2_CRED_PREFIX"] = f"CBCC-S2-Lab-{os.getpid()}"

from cognitive_memory.bootstrap import build_context
from cognitive_memory.bootstrap_bank import PAYLOAD_SHA256, PRODUCTION_DB, BootstrapError, file_identity, file_sha256, git_head
from cognitive_memory.cbcc_trust import (
    abort_permit,
    apply_governed,
    disable_test_owner,
    enroll_anchor,
    forget_consumption,
    mark_owner_available,
    read_consumption,
    reconcile_permit,
    register_test_owner,
    revoke_anchor,
)
from cognitive_memory.identity import issue_grant
from cognitive_memory.storage.write_profile import REQUIRED_CAPABILITIES, WHITELIST_VERSION

SERVICE = Path(__file__).resolve().parents[2]
PY = sys.executable
BANK = "cbcc-s2-isolation-20261114T081500Z"
OWNER = "agent:cbcc-s2-trust-owner"


def _stamp(minutes: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


class TrustOwnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        created = register_test_owner(self.ctx.db, OWNER)
        self.assertFalse(created["authorized"])
        self.assertNotIn("agent_token", created)
        mark_owner_available(self.ctx.db, OWNER)
        self.ctx.db.close()
        self.db = self.root / "data" / "memory.db"
        self.backup = self.root / "backup.bin"
        self.backup.write_bytes(b"trust-owner-backup")
        self.registry = self.root / "registry.json"
        self.approval_anchor = enroll_anchor(
            self.registry, purpose="operation_approval", scope="disposable",
            valid_from=_stamp(-5), valid_until=_stamp(90), issuer_role="operation_approver",
        )["anchor_id"]
        self.permit_anchor = enroll_anchor(
            self.registry, purpose="execution_permit", scope="disposable",
            valid_from=_stamp(-5), valid_until=_stamp(90), issuer_role="permit_issuer",
        )["anchor_id"]
        self.anchors = [self.approval_anchor, self.permit_anchor]
        self.permit_id = "cpermit_trust0001"
        self._sign_bundle()

    def tearDown(self) -> None:
        forget_consumption(self.permit_id)
        for anchor in self.anchors:
            forget_consumption(anchor)
        from cognitive_memory.cbcc_trust import _cred_delete
        for anchor in self.anchors:
            _cred_delete("key", anchor)
        self.tmp.cleanup()

    def _manifest_and_payloads(self) -> tuple[dict, dict, dict]:
        conn = sqlite3.connect(self.db)
        from cognitive_memory.cbcc_admission import logical_fingerprint
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        fingerprint = logical_fingerprint(conn)
        conn.close()
        volume, index = file_identity(self.db)
        manifest = {
            "schema_version": 1,
            "operation": "cbcc_s2_test_bank_bootstrap",
            "request_id": "s2-trust-owner-request",
            "target_environment": "disposable",
            "expected_database_fingerprint": file_sha256(self.db),
            "expected_migration_ids": migrations,
            "expected_code_commit": git_head(),
            "bank_id": BANK,
            "bank_name": "CBCC S2 isolation",
            "purpose": "cbcc_s2_isolation_test",
            "owner_principal_id": OWNER,
            "allowed_test_permissions": ["memory.read"],
            "test_data": {
                "synthetic_only": True,
                "source": "synthetic_cbcc_s2_fixture",
                "payload_sha256": PAYLOAD_SHA256,
                "evidence_count": 1,
            },
            "expires_at": _stamp(120),
            "approval": {"required": True, "approval_reference": "not-a-signature"},
        }
        common = {
            "schema_version": 1,
            "target_environment": "disposable",
            "bank_id": BANK,
            "owner_principal_id": OWNER,
            "evidence_payload_sha256": PAYLOAD_SHA256,
            "database_identity": {"volume": volume, "file_index": index},
            "logical_fingerprint": fingerprint,
            "migration_ids": migrations,
            "code_commit": git_head(),
            "window_start": _stamp(-5),
            "window_end": _stamp(90),
            "allowed_writes": ["agent_audit", "evidences", "memory_banks"],
        }
        approval = {
            **common,
            "kind": "operation_approval",
            "approval_id": "cappr_trust0001",
            "bank_name": "CBCC S2 isolation",
            "backup_sha256": file_sha256(self.backup),
            "forbidden_writes": ["agent_grants", "claims", "events", "memories", "outbox", "tms_beliefs"],
            "recovery": "stop_inspect_manual",
            "rollback": "no_overwrite",
        }
        permit = {
            **{key: value for key, value in common.items()},
            "kind": "execution_permit",
            "permit_id": self.permit_id,
            "approval_id": "cappr_trust0001",
            "expected_delta": {"memory_banks": 1, "evidences": 1, "agent_audit": 2, "agent_grants": 0},
        }
        return manifest, approval, permit

    def _sign_bundle(self) -> None:
        manifest, approval, permit = self._manifest_and_payloads()
        self.manifest = self.root / "manifest.json"
        self.manifest.write_text(json.dumps(manifest), encoding="utf-8")
        permit["manifest_sha256"] = file_sha256(self.manifest)
        approval_in = self.root / "approval-unsigned.json"
        permit_in = self.root / "permit-unsigned.json"
        approval_in.write_text(json.dumps(approval), encoding="utf-8")
        permit_in.write_text(json.dumps(permit), encoding="utf-8")
        self.approval = self.root / "approval.json"
        self.permit = self.root / "permit.json"
        self.assertEqual(self._cli_sign("operation_approval", self.approval_anchor, approval_in, self.approval), 0)
        self.assertEqual(self._cli_sign("execution_permit", self.permit_anchor, permit_in, self.permit), 0)
        self.assertNotIn("private", self.registry.read_text(encoding="utf-8"))
        self.assertNotIn("private", self.approval.read_text(encoding="utf-8"))

    def _cli_sign(self, purpose: str, anchor: str, payload: Path, out: Path) -> int:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        completed = subprocess.run(
            [PY, str(SERVICE / "scripts" / "cbcc_s2_trust.py"), "sign",
             "--registry", str(self.registry), "--anchor-id", anchor, "--purpose", purpose,
             "--payload", str(payload), "--out", str(out)],
            env=env, cwd=str(SERVICE), capture_output=True, text=True,
        )
        return completed.returncode

    def _apply(self):
        return apply_governed(self.db, self.manifest, self.approval, self.permit, self.registry, self.backup)

    def test_split_roles_apply_once_and_file_restore_does_not_replay(self) -> None:
        preimage = self.root / "preimage.db"
        shutil.copy2(self.db, preimage)
        result = self._apply()
        self.assertEqual(result["action"], "governed_apply")
        self.assertEqual(read_consumption(self.permit_id)["state"], "COMMITTED")
        postimage = self.root / "postimage.db"
        shutil.copy2(self.db, postimage)
        shutil.copy2(preimage, self.db)
        ledger = self.root / "ledger.txt"
        ledger.write_text("", encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "permit_consumed")
        shutil.copy2(postimage, self.db)
        conn = sqlite3.connect(self.db)
        grants = conn.execute("SELECT COUNT(*) FROM agent_grants WHERE agent_id=?", (OWNER,)).fetchone()[0]
        kind = conn.execute("SELECT kind FROM identity_principals WHERE id=?", (OWNER,)).fetchone()[0]
        validation = conn.execute(
            "SELECT validation_state FROM evidences WHERE bank_id=?",
            (BANK,),
        ).fetchone()[0]
        conn.close()
        self.assertEqual(grants, 0)
        self.assertEqual(kind, "agent")
        self.assertEqual(validation, "unverified")

    def test_one_process_cannot_sign_both_roles(self) -> None:
        runner = self.root / "both_roles.py"
        runner.write_text(
            "import json,sys\n"
            "from pathlib import Path\n"
            "from cognitive_memory.cbcc_trust import sign_with_anchor\n"
            "from cognitive_memory.bootstrap_bank import BootstrapError\n"
            "reg, anchor_a, anchor_b, payload = sys.argv[1:]\n"
            "body = json.loads(Path(payload).read_text(encoding='utf-8'))\n"
            "sign_with_anchor(Path(reg), anchor_a, body, purpose='operation_approval')\n"
            "try:\n"
            "    sign_with_anchor(Path(reg), anchor_b, body, purpose='execution_permit')\n"
            "except BootstrapError as exc:\n"
            "    print(exc.code)\n"
            "    raise SystemExit(2)\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        completed = subprocess.run(
            [PY, str(runner), str(self.registry), self.approval_anchor, self.permit_anchor, str(self.root / "approval-unsigned.json")],
            env=env, cwd=str(SERVICE), capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("role_conflict", completed.stdout)

    def test_registry_attacks(self) -> None:
        with self.assertRaises(BootstrapError) as caught:
            enroll_anchor(self.registry, purpose="operation_approval", scope="production",
                          valid_from=_stamp(-1), valid_until=_stamp(5), issuer_role="operation_approver")
        self.assertEqual(caught.exception.code, "production_enrollment_blocked")
        forged = json.loads(self.approval.read_text(encoding="utf-8"))
        forged["payload"]["bank_id"] = BANK
        forged["payload"]["bank_name"] = "forged"
        self.approval.write_text(json.dumps(forged), encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "signature_invalid")
        self._sign_bundle()
        revoke_anchor(self.registry, self.permit_anchor)
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "trust_revoked")
        body = json.loads(self.registry.read_text(encoding="utf-8"))
        for item in body["anchors"]:
            if item["anchor_id"] == self.approval_anchor:
                item["valid_until"] = _stamp(-1)
        self.registry.write_text(json.dumps(body), encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "trust_expired")

    def test_wrong_purpose_and_same_fingerprint_are_rejected(self) -> None:
        with self.assertRaises(BootstrapError) as caught:
            enroll_anchor(self.registry, purpose="execution_permit", scope="disposable",
                          valid_from=_stamp(-1), valid_until=_stamp(5), issuer_role="operation_approver")
        self.assertEqual(caught.exception.code, "trust_purpose_rejected")
        registry = json.loads(self.registry.read_text(encoding="utf-8"))
        original = next(item for item in registry["anchors"] if item["anchor_id"] == self.approval_anchor)
        clone = dict(original)
        clone["anchor_id"] = "cta_samefingerprint01"
        clone["purpose"] = "execution_permit"
        clone["issuer_role"] = "permit_issuer"
        registry["anchors"].append(clone)
        self.registry.write_text(json.dumps(registry), encoding="utf-8")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "trust_purpose_rejected")

    def test_sqlite_failure_requires_reconcile_and_does_not_abort_by_itself(self) -> None:
        conn = sqlite3.connect(self.db)
        conn.execute("CREATE TRIGGER s2_trust_audit BEFORE INSERT ON agent_audit BEGIN SELECT RAISE(ABORT, 'audit_fail'); END")
        conn.commit()
        conn.close()
        self._sign_bundle()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "bootstrap_failed")
        self.assertEqual(read_consumption(self.permit_id)["state"], "RECONCILE_REQUIRED")
        conn = sqlite3.connect(self.db)
        banks = conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (BANK,)).fetchone()[0]
        conn.close()
        self.assertEqual(banks, 0)
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "reconcile_required")
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        decision = reconcile_permit(self.db, manifest, self.permit_id)
        self.assertFalse(decision["ok"])
        aborted = abort_permit(self.db, manifest, self.permit_id)
        self.assertEqual(aborted["state"], "ABORTED")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "permit_aborted")

    def test_committed_sqlite_without_external_commit_reconciles(self) -> None:
        pre = self.root / "before-commit.db"
        shutil.copy2(self.db, pre)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env["CBCC_S2_CRASH_AT"] = "after_commit"
        completed = subprocess.run(
            [PY, str(SERVICE / "scripts" / "cbcc_s2_trust.py"), "apply",
             "--database", str(self.db), "--manifest", str(self.manifest),
             "--approval", str(self.approval), "--permit", str(self.permit),
             "--registry", str(self.registry), "--backup", str(self.backup)],
            env=env, cwd=str(SERVICE), capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 91)
        self.assertEqual(read_consumption(self.permit_id)["state"], "EXECUTING")
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "reconcile_required")
        manifest = json.loads(self.manifest.read_text(encoding="utf-8"))
        decision = reconcile_permit(self.db, manifest, self.permit_id)
        self.assertEqual(decision["state"], "COMMITTED")
        conn = sqlite3.connect(self.db)
        banks = conn.execute("SELECT COUNT(*) FROM memory_banks WHERE id=?", (BANK,)).fetchone()[0]
        conn.close()
        self.assertEqual(banks, 1)
        shutil.copy2(pre, self.db)

    def test_owner_with_grant_or_disabled_is_refused(self) -> None:
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        issue_grant(self.ctx.db, OWNER, permissions=["memory.read"], banks=["personal"], expires_in_sec=600)
        self.ctx.db.close()
        forget_consumption(self.permit_id)
        self._sign_bundle()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "owner_forbidden")
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        from cognitive_memory.identity import revoke_grant
        revoke_grant(self.ctx.db, OWNER, reason="unit")
        disable_test_owner(self.ctx.db, OWNER)
        self.ctx.db.close()
        forget_consumption(self.permit_id)
        self._sign_bundle()
        with self.assertRaises(BootstrapError) as caught:
            self._apply()
        self.assertEqual(caught.exception.code, "owner_disabled")

    def test_production_database_and_whitelist(self) -> None:
        with self.assertRaises(BootstrapError) as caught:
            apply_governed(PRODUCTION_DB, self.manifest, self.approval, self.permit, self.registry, self.backup)
        self.assertEqual(caught.exception.code, "production_database_refused")
        self.assertEqual(WHITELIST_VERSION, 1)
        self.assertEqual(len(REQUIRED_CAPABILITIES), 4)
