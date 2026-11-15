# -*- coding: utf-8 -*-
"""Admission checks for 037. Copies only. The live database is never opened with sqlite."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from cognitive_memory.storage.admitted_037 import (
    PRODUCTION_PURPOSE,
    PRODUCTION_TRUST_REGISTRY,
    REHEARSAL_PURPOSE,
    execute_admitted_037,
)
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import permit_sha256, recover_production_037
from cognitive_memory.storage.production_authorization import sign_operation_approval, sign_permit
from cognitive_memory.storage.production_change_review import (
    LIVE_PRODUCTION_MODE,
    PRODUCTION_EXECUTION_APPROVED,
)
from cognitive_memory.storage.production_guard import LIVE_PATH
from test_cbcc_m2a762_production import HEAD, _freeze_backup, _now, _permit, _seed, _state

CHILD = Path(__file__).resolve().parents[1] / "perf" / "m2a710_apply_child.py"
APPROVER = Ed25519PrivateKey.generate()
EXECUTOR = Ed25519PrivateKey.generate()


def _public(key: Ed25519PrivateKey) -> tuple[str, str]:
    raw = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii"), hashlib.sha256(raw).hexdigest()


def _write_trust(path: Path, purpose: str, approver: Ed25519PrivateKey, executor: Ed25519PrivateKey) -> None:
    anchors = []
    for key, role in ((approver, "operation_approver"), (executor, "execution_permit")):
        public, fingerprint = _public(key)
        anchors.append({
            "anchor_id": role,
            "purpose": purpose,
            "role": role,
            "public_key": public,
            "fingerprint": fingerprint,
            "not_before": _now(-2),
            "not_after": _now(4),
        })
    path.write_text(json.dumps({"anchors": anchors}), encoding="utf-8")


def _bundle(db: Path, backup: Path, trust: Path, *, operation: str = "APPLY_037", executor=EXECUTOR, approver=APPROVER, purpose: str = REHEARSAL_PURPOSE):
    if operation == "APPLY_037" and not backup.is_file():
        _freeze_backup(db, backup)
    permit, _old = _permit(db, backup, operation=operation)
    execution = sign_permit(
        permit, executor, authorizer="rehearsal-executor", authorized_at=_now(),
        valid_from=_now(-1), valid_until=_now(2),
    )
    from cognitive_memory.storage.admitted_037 import APPLY_DIFF, ROLLBACK_DIFF
    body = {
        "approval_id": "approval-" + permit["permit_id"],
        "permit_id": permit["permit_id"],
        "permit_sha256": permit_sha256(permit),
        "git_commit": permit["git_commit"],
        "operation": permit["operation"],
        "expected_diff": APPLY_DIFF if operation == "APPLY_037" else ROLLBACK_DIFF,
        "maintenance_window": permit["maintenance_window"],
        "target_identity": {
            key: permit["target_identity"][key]
            for key in ("volume_serial", "file_index", "size", "sha256")
        },
        "backup_sha256": permit["backup_sha256"],
        "backup_digest": permit["backup_digest"],
        "backup_identity": permit["backup_identity"],
        "migrations": permit["migrations"],
        "target_path": str(db.resolve()),
    }
    operation_approval = sign_operation_approval(
        body, approver, authorizer="rehearsal-approver", authorized_at=_now(),
        valid_from=_now(-1), valid_until=_now(2),
    )
    _write_trust(trust, purpose, approver, executor)
    return permit, execution, operation_approval


def _run(db: Path, backup: Path, audit: Path, **kwargs):
    trust = kwargs.pop("trust", audit.parent / "trust.json")
    operation = kwargs.pop("operation", "APPLY_037")
    permit, execution, operation_approval = _bundle(db, backup, trust, operation=operation, **kwargs)
    return execute_admitted_037(
        db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
        audit_path=audit, ledger_path=audit.parent / "ledger.db",
    )


class AdmissionTests(unittest.TestCase):
    def test_apply_and_rollback_use_separate_permits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=3)
            _freeze_backup(db, backup)
            applied = _run(db, backup, base / "apply.jsonl")
            self.assertEqual(applied["permit_state"], "COMMITTED")
            self.assertEqual(_state(db)[:2], (1, 1))
            rolled = _run(db, backup, base / "rollback.jsonl", operation="ROLLBACK_037")
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertNotEqual(applied["permit_id"], rolled["permit_id"])
            self.assertEqual(_state(db), (0, 0, 0))

    def test_same_permit_cannot_be_consumed_twice(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(db, backup, trust)
            audit = base / "audit.jsonl"
            ledger = base / "ledger.db"
            def stop_after_claim() -> None:
                raise IsolatedMigrationError("stop_after_claim", committed=False)

            with self.assertRaises(IsolatedMigrationError):
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=audit, ledger_path=ledger, after_claim=stop_after_claim,
                )
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=audit, ledger_path=ledger,
                )
            self.assertEqual(str(caught.exception), "permit_not_consumable")
            self.assertEqual(_state(db), (0, 0, 0))

    def test_bad_and_expired_signatures_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(db, backup, trust)
            execution["signature"] = execution["signature"][:-4] + "AAAA"
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "signature_rejected")
            self.assertFalse((base / "ledger.db").exists())
            expired = sign_permit(
                permit, EXECUTOR, authorizer="rehearsal-executor", authorized_at=_now(-3),
                valid_from=_now(-3), valid_until=_now(-2),
            )
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, expired, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "signer_expired")

    def test_identity_and_schema_mismatches_stop_before_a_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=2)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, _execution, _operation = _bundle(db, backup, trust)
            permit["target_identity"]["size"] = int(permit["target_identity"]["size"]) + 1
            execution = sign_permit(
                permit, EXECUTOR, authorizer="rehearsal-executor", authorized_at=_now(),
                valid_from=_now(-1), valid_until=_now(2),
            )
            from cognitive_memory.storage.admitted_037 import APPLY_DIFF
            body = {
                "approval_id": "approval-" + permit["permit_id"],
                "permit_id": permit["permit_id"],
                "permit_sha256": permit_sha256(permit),
                "git_commit": permit["git_commit"],
                "operation": permit["operation"],
                "expected_diff": APPLY_DIFF,
                "maintenance_window": permit["maintenance_window"],
                "target_identity": {
                    key: permit["target_identity"][key]
                    for key in ("volume_serial", "file_index", "size", "sha256")
                },
                "backup_sha256": permit["backup_sha256"],
                "backup_digest": permit["backup_digest"],
                "backup_identity": permit["backup_identity"],
                "migrations": permit["migrations"],
                "target_path": str(db.resolve()),
            }
            operation_approval = sign_operation_approval(
                body, APPROVER, authorizer="rehearsal-approver", authorized_at=_now(),
                valid_from=_now(-1), valid_until=_now(2),
            )
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "identity_mismatch")
            self.assertFalse((base / "ledger.db").exists())
            conn = sqlite3.connect(db)
            conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES ('035_cross_bank_dependency', '2020-01-01T00:00:00Z')")
            conn.commit()
            conn.close()
            permit, execution, operation_approval = _bundle(db, backup, trust)
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "forbidden_schema_present")
            self.assertEqual(_state(db)[0], 0)

    def test_lock_and_page_budget_do_not_leave_037(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db, rows=4)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(db, backup, trust)
            holder = sqlite3.connect(db)
            holder.execute("BEGIN IMMEDIATE")
            try:
                with self.assertRaises(IsolatedMigrationError):
                    execute_admitted_037(
                        db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                        audit_path=base / "locked.jsonl", ledger_path=base / "locked-ledger.db",
                    )
            finally:
                holder.rollback()
                holder.close()
            self.assertEqual(_state(db), (0, 0, 0))
            full = base / "full.db"
            full_backup = base / "full-backup.db"
            _seed(full, rows=4)
            _freeze_backup(full, full_backup)
            full_trust = base / "full-trust.json"
            full_permit, full_execution, full_operation = _bundle(full, full_backup, full_trust)

            def prepare(conn: sqlite3.Connection) -> None:
                count = int(conn.execute("PRAGMA page_count").fetchone()[0])
                conn.execute("PRAGMA max_page_count=" + str(count))

            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    full, full_permit, full_execution, full_operation, trust_path=full_trust,
                    observed_commit=HEAD, audit_path=base / "full.jsonl",
                    ledger_path=base / "full-ledger.db", prepare_locked=prepare,
                )
            self.assertIn("full", str(caught.exception).lower())
            self.assertEqual(_state(full), (0, 0, 0))

    def test_process_kill_before_and_after_commit(self) -> None:
        for stage, expect in (("before_commit", (0, 0)), ("after_commit", (1, 1))):
            with self.subTest(stage=stage):
                base = Path(tempfile.mkdtemp())
                db = base / "memory.db"
                backup = base / "backup.db"
                _seed(db, rows=2)
                _freeze_backup(db, backup)
                trust = base / "trust.json"
                permit, execution, operation_approval = _bundle(db, backup, trust)
                (base / "permit.json").write_text(json.dumps(permit), encoding="utf-8")
                (base / "execution.json").write_text(json.dumps(execution), encoding="utf-8")
                (base / "operation.json").write_text(json.dumps(operation_approval), encoding="utf-8")
                env = os.environ.copy()
                env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
                proc = subprocess.Popen(
                    [sys.executable, str(CHILD), stage, str(base), HEAD],
                    cwd=str(Path(__file__).resolve().parents[2]),
                    env=env,
                )
                deadline = time.time() + 30
                ready = base / "ready"
                while time.time() < deadline and not ready.exists():
                    if proc.poll() is not None:
                        break
                    time.sleep(0.05)
                self.assertTrue(ready.exists(), stage)
                self.assertIsNone(proc.poll())
                killed = subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True, text=True)
                proc.wait(timeout=15)
                self.assertEqual(killed.returncode, 0)
                self.assertEqual(_state(db)[:2], expect)
                if stage == "before_commit":
                    recovered = recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
                    self.assertFalse(recovered["executed"])
                    self.assertEqual(_state(db)[:2], (0, 0))
                else:
                    import sqlite3 as sqlite
                    conn = sqlite.connect((base / "ledger.db").resolve().as_uri() + "?mode=rw", uri=True)
                    conn.execute("UPDATE permit_consumption SET state='EXECUTING' WHERE permit_id=?", (permit["permit_id"],))
                    conn.commit()
                    conn.close()
                    recovered = recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
                    self.assertEqual(recovered["state"], "RECONCILED")
                    self.assertFalse(recovered["executed"])
                    self.assertEqual(_state(db)[:2], (1, 1))

    def test_commit_unknown_recovery_does_not_replay_sql(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            original = db.read_bytes()
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(db, backup, trust)

            def corrupt() -> None:
                db.write_bytes(b"not a database")

            with self.assertRaises(Exception):
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db", after_claim=corrupt,
                )
            with self.assertRaises(IsolatedMigrationError) as unknown:
                recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
            self.assertEqual(str(unknown.exception), "commit_unknown")
            db.write_bytes(original)
            recovered = recover_production_037(db, base / "ledger.db", permit["permit_id"], base / "recover.jsonl")
            self.assertEqual(recovered["state"], "FAILED")
            self.assertFalse(recovered["executed"])
            with self.assertRaises(IsolatedMigrationError) as replay:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(replay.exception), "permit_not_consumable")
            self.assertEqual(_state(db), (0, 0, 0))

    def test_live_database_rejects_rehearsal_keys_and_environment(self) -> None:
        self.assertEqual(LIVE_PRODUCTION_MODE, "closed")
        self.assertIs(PRODUCTION_EXECUTION_APPROVED, False)
        self.assertFalse(PRODUCTION_TRUST_REGISTRY.exists())
        os.environ["MNEMOSYNE_ALLOW_LIVE"] = "1"
        os.environ["MNEMOSYNE_037_EXECUTE"] = "1"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                with self.assertRaises(IsolatedMigrationError) as caught:
                    execute_admitted_037(
                        LIVE_PATH, {"permit_id": "x"}, {"signature": "aa", "public_key": "aa"},
                        {"role": "operation_approver"}, trust_path=base / "trust.json",
                        observed_commit=HEAD, audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                    )
                self.assertIn(str(caught.exception), {"signature_malformed", "signature_required", "signature_rejected"})
                shape = base / "shape.db"
                shape_backup = base / "shape-backup.db"
                _seed(shape)
                _freeze_backup(shape, shape_backup)
                permit, _old = _permit(shape, shape_backup)
                permit["permit_id"] = "live-rejected"
                execution = sign_permit(
                    permit, EXECUTOR, authorizer="rehearsal-executor", authorized_at=_now(),
                    valid_from=_now(-1), valid_until=_now(2),
                )
                from cognitive_memory.storage.admitted_037 import APPLY_DIFF
                body = {
                    "approval_id": "approval-live-rejected",
                    "permit_id": permit["permit_id"],
                    "permit_sha256": permit_sha256(permit),
                    "git_commit": permit["git_commit"],
                    "operation": permit["operation"],
                    "expected_diff": APPLY_DIFF,
                    "maintenance_window": permit["maintenance_window"],
                    "target_identity": {
                        key: permit["target_identity"][key]
                        for key in ("volume_serial", "file_index", "size", "sha256")
                    },
                    "backup_sha256": permit["backup_sha256"],
                    "backup_digest": permit["backup_digest"],
                    "backup_identity": permit["backup_identity"],
                    "migrations": permit["migrations"],
                    "target_path": str(LIVE_PATH.resolve()),
                }
                operation_approval = sign_operation_approval(
                    body, APPROVER, authorizer="rehearsal-approver", authorized_at=_now(),
                    valid_from=_now(-1), valid_until=_now(2),
                )
                _write_trust(base / "trust.json", REHEARSAL_PURPOSE, APPROVER, EXECUTOR)
                with self.assertRaises(IsolatedMigrationError) as live:
                    execute_admitted_037(
                        LIVE_PATH, permit, execution, operation_approval, trust_path=base / "trust.json",
                        observed_commit=HEAD, audit_path=base / "live.jsonl", ledger_path=base / "live-ledger.db",
                    )
                self.assertEqual(str(live.exception), "production_trust_path_required")
                self.assertFalse((base / "live-ledger.db").exists())
        finally:
            os.environ.pop("MNEMOSYNE_ALLOW_LIVE", None)
            os.environ.pop("MNEMOSYNE_037_EXECUTE", None)
        self.assertEqual(LIVE_PRODUCTION_MODE, "closed")
        self.assertIs(PRODUCTION_EXECUTION_APPROVED, False)

    def test_production_purpose_cannot_authorize_a_copy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(
                db, backup, trust, purpose=PRODUCTION_PURPOSE,
            )
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "trust_anchor_role_mismatch")

    def test_one_key_cannot_hold_both_roles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            _freeze_backup(db, backup)
            trust = base / "trust.json"
            permit, execution, operation_approval = _bundle(db, backup, trust, approver=EXECUTOR, executor=EXECUTOR)
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_admitted_037(
                    db, permit, execution, operation_approval, trust_path=trust, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "key_role_conflict")
