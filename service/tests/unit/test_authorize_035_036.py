# -*- coding: utf-8 -*-
"""Authorization tests for 035/036. Keys here are ephemeral and are not production permits."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.authorize_035_036 import (
    APPLY_OPERATION,
    ROLLBACK_OPERATION,
    AuthorizationError,
    sign_permit,
)
from cognitive_memory.storage.migrate_035_036 import execute_035_036
from cognitive_memory.storage.production_035_036 import execute_authorized_035_036, reconcile_unknown
from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity, sha256_file


NOW = datetime(2026, 11, 17, tzinfo=timezone.utc)
COMMIT = "b9fb89575b3b53082aa3359f7530a5b675e9f475"
EXECUTOR = "a" * 64


def _make_034(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    for mid in ("033_scenario_membership_object_index", "034_tms_home_bank_grant_revision"):
        conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES (?, ?)", (mid, "2026-11-15T00:00:00Z"))
    conn.execute("CREATE TABLE claims (id TEXT PRIMARY KEY, bank_id TEXT, surface TEXT)")
    conn.execute("INSERT INTO claims VALUES ('c1', 'bank-a', 'keep')")
    conn.execute("CREATE TABLE evidences (id TEXT PRIMARY KEY, bank_id TEXT)")
    conn.execute("INSERT INTO evidences VALUES ('e1', 'bank-a')")
    conn.execute("CREATE TABLE tms_beliefs (node_id TEXT, status TEXT, home_bank_id TEXT)")
    conn.execute("INSERT INTO tms_beliefs VALUES ('c1', 'in', 'bank-a')")
    conn.execute("CREATE TABLE agent_grants (id TEXT PRIMARY KEY, agent_id TEXT)")
    conn.execute("INSERT INTO agent_grants VALUES ('g1', 'agent:link')")
    conn.execute("CREATE TABLE knowledge_nodes (id TEXT PRIMARY KEY, status TEXT, scope_json TEXT)")
    conn.execute("INSERT INTO knowledge_nodes VALUES ('k1', 'validated', NULL)")
    conn.commit()
    conn.close()


def _view(path: Path) -> dict:
    ident = file_identity(path)
    return {
        "volume_serial": ident["volume_serial"],
        "file_index": int(ident["file_index"]),
        "size": int(ident["size"]),
        "links": int(ident["links"]),
        "sha256": sha256_file(path),
    }


class Authorize035036Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        self.db = self.root / "copy.db"
        _make_034(self.db)
        self.backup = self.root / "backup.db"
        self.backup.write_bytes(self.db.read_bytes())
        self.ledger = self.root / "permits.db"
        self.audit = self.root / "audit.jsonl"
        self.key = Ed25519PrivateKey.generate()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _permit(self, operation: str = APPLY_OPERATION, **overrides):
        ident = _view(self.db)
        backup = file_identity(self.backup)
        if operation == APPLY_OPERATION:
            required = ["033_scenario_membership_object_index", "034_tms_home_bank_grant_revision"]
            absent = [
                "035_cross_bank_dependency",
                "036_execution_context_and_cursor",
                "037_events_recorded_index",
            ]
            migrations = ["035_cross_bank_dependency", "036_execution_context_and_cursor"]
        else:
            required = ["035_cross_bank_dependency", "036_execution_context_and_cursor"]
            absent = ["037_events_recorded_index"]
            migrations = []
        permit = {
            "permit_id": overrides.pop("permit_id", "permit-test-1"),
            "operation": operation,
            "git_commit": COMMIT,
            "executor_sha256": EXECUTOR,
            "expires_at": "2026-11-30T00:00:00Z",
            "maintenance_window": {"not_before": "2026-11-01T00:00:00Z", "not_after": "2026-12-01T00:00:00Z"},
            "target_path": str(self.db.resolve()),
            "target_identity": ident,
            "backup_path": str(self.backup.resolve()),
            "backup_sha256": sha256_file(self.backup),
            "backup_identity": {
                "volume_serial": backup["volume_serial"],
                "file_index": int(backup["file_index"]),
                "size": int(backup["size"]),
            },
            "schema_expectation": {"required": required, "absent": absent},
            "approver_id": "person-approver",
            "executor_id": "person-executor",
            "migrations": migrations,
        }
        permit.update(overrides)
        approval = sign_permit(
            permit,
            self.key,
            authorized_at="2026-11-17T00:00:00Z",
            valid_from="2026-11-01T00:00:00Z",
            valid_until="2026-12-01T00:00:00Z",
        )
        return permit, approval

    def _run(self, permit, approval, **kwargs):
        return execute_authorized_035_036(
            kwargs.pop("db_path", self.db),
            permit,
            approval,
            observed_commit=kwargs.pop("observed_commit", COMMIT),
            observed_executor_sha256=kwargs.pop("observed_executor_sha256", EXECUTOR),
            executor_id=kwargs.pop("executor_id", "person-executor"),
            ledger_path=self.ledger,
            audit_path=self.audit,
            now=kwargs.pop("now", NOW),
            phase=kwargs.pop("phase", None),
        )

    def test_apply_and_rollback_permits_are_separate(self) -> None:
        permit, approval = self._permit()
        result = self._run(permit, approval)
        self.assertEqual(result["status"], "applied")
        self.db_changed = _view(self.db)
        rollback_permit, rollback_approval = self._permit(ROLLBACK_OPERATION, permit_id="permit-rollback-1")
        restored = self._run(rollback_permit, rollback_approval)
        self.assertEqual(restored["status"], "ready")
        self.assertTrue(restored["same_file_index"])
        with self.assertRaises(AuthorizationError) as reused:
            self._run(permit, approval)
        self.assertEqual(reused.exception.code, "permit_not_consumable")

    def test_rejections_do_not_consume_or_open_the_live_file(self) -> None:
        before = LIVE_PATH.stat()
        permit, approval = self._permit()
        with self.assertRaises(AuthorizationError) as live:
            self._run(permit, approval, db_path=LIVE_PATH)
        self.assertEqual(live.exception.code, "live_target_not_in_permit")
        approval["signature"] = "A" + approval["signature"][1:]
        with self.assertRaises(AuthorizationError) as forged:
            self._run(permit, approval)
        self.assertIn(forged.exception.code, {"signature_rejected", "signature_malformed"})
        permit, approval = self._permit(permit_id="expired")
        with self.assertRaises(AuthorizationError) as expired:
            self._run(permit, approval, now=datetime(2026, 11, 30, tzinfo=timezone.utc))
        self.assertEqual(expired.exception.code, "permit_expired")
        permit, approval = self._permit(permit_id="other-commit")
        with self.assertRaises(AuthorizationError) as commit:
            self._run(permit, approval, observed_commit="0" * 40)
        self.assertEqual(commit.exception.code, "git_commit_mismatch")
        permit, approval = self._permit(permit_id="other-hash")
        with self.assertRaises(AuthorizationError) as hashed:
            self._run(permit, approval, observed_executor_sha256="b" * 64)
        self.assertEqual(hashed.exception.code, "executor_hash_mismatch")
        permit, approval = self._permit(permit_id="other-migration")
        permit["migrations"] = ["036_execution_context_and_cursor", "035_cross_bank_dependency"]
        approval = sign_permit(
            permit, self.key, authorized_at="2026-11-17T00:00:00Z",
            valid_from="2026-11-01T00:00:00Z", valid_until="2026-12-01T00:00:00Z",
        )
        with self.assertRaises(AuthorizationError) as migrated:
            self._run(permit, approval)
        self.assertEqual(migrated.exception.code, "migration_list_rejected")
        foreign, foreign_approval = self._permit(permit_id="foreign")
        foreign["operation"] = "APPLY_037"
        foreign_approval = sign_permit(
            foreign, self.key, authorized_at="2026-11-17T00:00:00Z",
            valid_from="2026-11-01T00:00:00Z", valid_until="2026-12-01T00:00:00Z",
        )
        with self.assertRaises(AuthorizationError) as borrowed:
            self._run(foreign, foreign_approval)
        self.assertEqual(borrowed.exception.code, "foreign_permit_rejected")
        permit, approval = self._permit(permit_id="same-person")
        with self.assertRaises(AuthorizationError) as same:
            self._run(permit, approval, executor_id="person-approver")
        self.assertEqual(same.exception.code, "roles_not_separated")
        self.assertEqual(LIVE_PATH.stat().st_mtime_ns, before.st_mtime_ns)
        self.assertEqual(LIVE_PATH.stat().st_size, before.st_size)
        conn = sqlite3.connect(self.db)
        self.assertNotIn("035_cross_bank_dependency", {row[0] for row in conn.execute("SELECT id FROM schema_migrations")})
        conn.close()

    def test_failure_consumes_the_permit(self) -> None:
        permit, approval = self._permit(permit_id="will-fail")

        def phase(name: str) -> None:
            if name.startswith("before_commit_035"):
                raise RuntimeError("injected")

        with self.assertRaises(RuntimeError):
            self._run(permit, approval, phase=phase)
        with self.assertRaises(AuthorizationError) as again:
            self._run(permit, approval, phase=phase)
        self.assertEqual(again.exception.code, "permit_not_consumable")

    def test_concurrent_claim_allows_one(self) -> None:
        permit, approval = self._permit(permit_id="race")
        errors: list[str] = []
        ok: list[str] = []

        def run() -> None:
            try:
                result = self._run(permit, approval)
                ok.append(result["status"])
            except AuthorizationError as exc:
                errors.append(exc.code)

        threads = [threading.Thread(target=run), threading.Thread(target=run)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(ok, ["applied"])
        self.assertEqual(errors, ["permit_not_consumable"])

    def test_commit_unknown_is_classified_without_another_write(self) -> None:
        permit, approval = self._permit(permit_id="crash")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
        env["M035_DB"] = str(self.db)
        env["M035_BACKUP"] = str(self.backup)
        env["M035_LEDGER"] = str(self.ledger)
        env["M035_AUDIT"] = str(self.audit)
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("m035_auth_worker.py"))],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 91, proc.stderr)
        seen = reconcile_unknown(self.db, "crash", self.ledger)
        self.assertEqual(seen["status"], "ready")
        self.assertTrue(seen["new_permit_required"])
        with self.assertRaises(AuthorizationError):
            self._run(permit, approval)

    def test_copy_entry_still_refuses_the_live_path(self) -> None:
        with self.assertRaises(Exception) as refused:
            execute_035_036(LIVE_PATH, expected_sha256="0" * 64, source_label="live")
        self.assertIn("live_production_database", str(refused.exception))


if __name__ == "__main__":
    unittest.main()
