# -*- coding: utf-8 -*-
"""Revision, commit classification, outbox, grant races, and lock recovery."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import (
    FederationError,
    classify_evaluation,
    evaluate_claim,
    flush_notifications,
    process_bank,
    publish_source,
    register_dependency,
    resume_if_uncommitted,
)
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant
from cognitive_memory.identity.grants import DEFAULT_GRANT_CACHE


def _python() -> str:
    return os.environ.get(
        "M2A72_PYTHON",
        r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe",
    )


class ReliabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        self.assertNotIn("mnemosyne memory bank", str(self.db.path).lower())
        self.assertEqual(self.db.connect().execute("PRAGMA synchronous").fetchone()[0], 2)
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("src", "bank-b", "bank-c"):
                conn.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?,?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
            for bank, eid in (("src", "evd"), ("bank-c", "evd-c")):
                conn.execute(
                    """
                    INSERT INTO evidences(
                      id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                      independence_key, root_source_id, producer, role_hint, validation_state,
                      security_json, chain_json, metadata_json, created_at, updated_at
                    ) VALUES (?, ?, 'synthetic', '', ?, 'partial', '', '', 't', 'support',
                             'unverified', '{}', '[]', '{}', ?, ?)
                    """,
                    (eid, bank, "fp-" + eid, now, now),
                )
            for bank, cid in (("bank-b", "clm-b"), ("bank-c", "clm-c")):
                conn.execute(
                    """
                    INSERT INTO claims(
                      id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                      verification_status, scope_json, created_at, updated_at
                    ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                    """,
                    (cid, bank, "h-" + cid, now, now),
                )
        register_agent(self.db, agent_id="svc:one", display_name="one", metadata={"principal_type": "service"})
        register_agent(self.db, agent_id="svc:two", display_name="two", metadata={"principal_type": "service"})
        issue_grant(self.db, "svc:one", permissions=["memory.read", "memory.write"], banks=["src", "bank-b"], expires_in_sec=600)
        issue_grant(self.db, "svc:two", permissions=["memory.read", "memory.write"], banks=["bank-c"], expires_in_sec=600)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _publish(self, revision: int, lifecycle: str, ref: str = "evd", bank: str = "src") -> dict:
        return publish_source(
            self.db, source_bank_id=bank, source_object_ref=ref, source_object_type="evidence",
            revision=revision, lifecycle=lifecycle,
            belief="available" if lifecycle == "active" else "unknown",
            event_sequence=revision,
            state_reason=lifecycle,
        )

    def _dep(self, agent: str, consumer: str, claim: str, source_bank: str, ref: str, key: str) -> None:
        register_dependency(
            self.db, agent_id=agent, consumer_bank_id=consumer, consumer_instance_id=claim,
            source_bank_id=source_bank, source_object_ref=ref, source_object_type="evidence",
            dependency_group_id="g1", idempotency_key=key,
        )

    def _head(self, ref: str = "evd"):
        return self.db.connect().execute(
            "SELECT revision, lifecycle FROM source_head WHERE source_object_ref=?",
            (ref,),
        ).fetchone()

    def _beliefs(self, claim: str):
        return self.db.connect().execute(
            "SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?",
            (claim,),
        ).fetchone()

    def test_revision_order_duplicates_and_gaps(self) -> None:
        for revision in (1, 2, 3):
            result = self._publish(revision, "active")
            self.assertTrue(result["accepted"])
        self.assertEqual(int(self._head()["revision"]), 3)
        duplicate = self._publish(3, "revoked")
        self.assertFalse(duplicate["accepted"])
        self.assertEqual(self._head()["lifecycle"], "active")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-1")
        deps = self.db.connect().execute("SELECT COUNT(*) AS n FROM cross_bank_dependency").fetchone()["n"]
        register_dependency(
            self.db, agent_id="svc:one", consumer_bank_id="bank-b", consumer_instance_id="clm-b",
            source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="dep-1",
        )
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM cross_bank_dependency").fetchone()["n"], deps)
        process_bank(self.db, "bank-b")
        later = self._publish(12, "active")
        self.assertTrue(later["accepted"])
        older = self._publish(11, "revoked")
        self.assertFalse(older["accepted"])
        self.assertEqual(int(self._head()["revision"]), 12)
        self.assertEqual(self._head()["lifecycle"], "active")
        process_bank(self.db, "bank-b")
        repair = self.db.connect().execute(
            "SELECT repair_json FROM federation_cursor WHERE consumer_bank_id='bank-b'"
        ).fetchone()["repair_json"]
        self.assertIn("gap", repair)
        self.assertEqual(int(self._head()["revision"]), 12)
        self._publish(13, "active")
        self._publish(15, "expired")
        process_bank(self.db, "bank-b")
        self.assertEqual(int(self._head()["revision"]), 15)
        self.assertEqual(self._head()["lifecycle"], "expired")
        invented = self.db.connect().execute(
            """
            SELECT COUNT(*) AS n FROM events
            WHERE event_type LIKE 'tms.dependency.%'
              AND CAST(json_extract(payload_json, '$.source_revision') AS INTEGER) IN (11, 14)
              AND json_extract(payload_json, '$.lifecycle') = 'expired'
            """
        ).fetchone()["n"]
        self.assertEqual(invented, 0)
        self.assertEqual(self._beliefs("clm-b")["status"], "unknown")
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"], 0)
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'").fetchone()["n"], 0)

    def test_missing_head_is_not_inferred_and_restart_is_stable(self) -> None:
        self._publish(10, "active")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-gap")
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM source_head WHERE source_object_ref='evd'")
        process_bank(self.db, "bank-b")
        status = self.db.connect().execute(
            "SELECT dependency_status FROM cross_bank_dependency WHERE consumer_instance_id='clm-b'"
        ).fetchone()["dependency_status"]
        self.assertEqual(status, "STALE")
        self.assertEqual(self._beliefs("clm-b")["status"], "unknown")
        self.db.close()
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = ctx.db
        self._publish(12, "active")
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-b")
        self.assertEqual(int(self._head()["revision"]), 12)
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'").fetchone()["n"], 1)

    def test_concurrent_revisions_keep_the_highest_head(self) -> None:
        data = self.tmp.name
        self.db.close()
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        worker = Path(__file__).with_name("m2a73_worker.py")
        procs = [
            subprocess.Popen(
                [_python(), str(worker), "publish", data, revision, lifecycle],
                cwd=str(Path(__file__).resolve().parents[2]),
                env=env,
            )
            for revision, lifecycle in (("9", "active"), ("4", "revoked"))
        ]
        codes = [proc.wait(timeout=30) for proc in procs]
        self.assertEqual(codes, [0, 0])
        ctx = build_context(data_dir=data, token="node-token")
        self.db = ctx.db
        head = self._head()
        self.assertEqual(int(head["revision"]), 9)
        self.assertEqual(head["lifecycle"], "active")
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_commit_unknown_is_not_retried(self) -> None:
        self._publish(1, "active")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-commit")
        unknown = classify_evaluation(self.db, home_bank_id="bank-b", claim_id="clm-b", idempotency_key="eval-1")
        self.assertEqual(unknown["state"], "NOT_COMMITTED")
        first = resume_if_uncommitted(
            self.db, "clm-b", home_bank_id="bank-b", reason="test",
            expected_revision=None, idempotency_key="eval-1",
        )
        self.assertTrue(first["retried"])
        self.assertEqual(self._beliefs("clm-b")["status"], "in")
        again = resume_if_uncommitted(
            self.db, "clm-b", home_bank_id="bank-b", reason="test",
            expected_revision=None, idempotency_key="eval-1",
        )
        self.assertFalse(again["retried"])
        self.assertEqual(again["state"], "COMMITTED")
        self.db.connect().execute("DELETE FROM idempotency_keys WHERE key='eval-1'")
        uncertain = resume_if_uncommitted(
            self.db, "clm-b", home_bank_id="bank-b", reason="test",
            expected_revision=None, idempotency_key="eval-1",
        )
        self.assertEqual(uncertain["state"], "COMMIT_UNKNOWN")
        self.assertFalse(uncertain["retried"])
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'").fetchone()["n"], 1)
        self.assertEqual(self._beliefs("clm-b")["status"], "in")

    def test_flush_is_idempotent_for_one_belief(self) -> None:
        self._publish(1, "active")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-flush")
        with self.assertRaises(FederationError):
            evaluate_claim(
                self.db, "clm-b", home_bank_id="bank-b", reason="seed",
                expected_revision=None, idempotency_key="flush-seed", crash_at="before_notify",
            )
        self.assertEqual(self._beliefs("clm-b")["status"], "in")
        notices = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"]
        self.assertEqual(notices, 0)
        first = flush_notifications(self.db, "bank-b")
        second = flush_notifications(self.db, "bank-b")
        self.assertEqual(first["sent"], ["clm-b"])
        self.assertEqual(second["sent"], [])
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 1)
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["n"], 1)
        self.assertEqual(self.db.connect().execute(
            """
            SELECT outbox.status FROM outbox
            JOIN events ON events.event_id = outbox.event_id
            WHERE events.event_type='tms.belief.recomputed'
            """
        ).fetchone()["status"], "sent")

    def test_two_flushers_send_one_notice(self) -> None:
        self._publish(1, "active")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-race-flush")
        with self.assertRaises(FederationError):
            evaluate_claim(
                self.db, "clm-b", home_bank_id="bank-b", reason="seed",
                expected_revision=None, idempotency_key="flush-race", crash_at="before_notify",
            )
        self.db.close()
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        worker = Path(__file__).with_name("m2a73_worker.py")
        procs = [
            subprocess.Popen(
                [_python(), str(worker), "flush", self.tmp.name],
                cwd=str(Path(__file__).resolve().parents[2]),
                env=env,
            )
            for _ in range(2)
        ]
        self.assertEqual([proc.wait(timeout=30) for proc in procs], [0, 0])
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = ctx.db
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 1)
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"], 1)

    def test_revoke_before_transaction_cannot_produce_in(self) -> None:
        outcome = self._hold_and_release("before_eval_txn", revoke_while_held=True)
        self.assertNotEqual(outcome["status"], "in")
        self.assertEqual(outcome["out"], 0)
        self.assertEqual(outcome["integrity"], "ok")

    def test_open_transaction_linearizes_before_revoke(self) -> None:
        outcome = self._hold_and_release("inside_eval_txn", revoke_while_held=False)
        self.assertTrue(outcome["lock_observed"])
        self.assertEqual(outcome["status_before_reprocess"], "in")
        self.assertEqual(outcome["status"], "unknown")
        self.assertEqual(outcome["out"], 0)
        self.assertGreaterEqual(outcome["historical_in"], 1)
        self.assertEqual(outcome["integrity"], "ok")

    def test_one_revoked_grant_does_not_affect_the_other_bank(self) -> None:
        self._publish(1, "active")
        self._publish(1, "active", ref="evd-c", bank="bank-c")
        self._dep("svc:one", "bank-b", "clm-b", "src", "evd", "dep-b")
        self._dep("svc:two", "bank-c", "clm-c", "bank-c", "evd-c", "dep-c")
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-c")
        self.assertEqual(self._beliefs("clm-b")["status"], "in")
        self.assertEqual(self._beliefs("clm-c")["status"], "in")
        before = int(self.db.connect().execute(
            "SELECT revision FROM agent_grants WHERE agent_id='svc:one'"
        ).fetchone()["revision"])
        revoke_grant(self.db, "svc:one", reason="race")
        after = int(self.db.connect().execute(
            "SELECT revision FROM agent_grants WHERE agent_id='svc:one' ORDER BY created_at DESC LIMIT 1"
        ).fetchone()["revision"])
        self.assertGreater(after, before)
        DEFAULT_GRANT_CACHE.put("svc:one", {"id": "stale", "revision": before, "revoked_at": None})
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-c")
        self.assertEqual(self._beliefs("clm-b")["status"], "unknown")
        self.assertEqual(self._beliefs("clm-c")["status"], "in")
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"], 0)
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'").fetchone()["n"], 0)

    def test_lock_timeout_is_not_success_and_release_recovers(self) -> None:
        data = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(data.cleanup)
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        for key in list(env):
            if key.startswith("DSH_MEMORY") or key.startswith("M2A73_"):
                env.pop(key, None)
        worker = Path(__file__).with_name("m2a73_worker.py")
        proc = subprocess.Popen(
            [_python(), str(worker), "hold", data.name, "inside_eval_txn"],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
        )
        marker = Path(data.name) / "marker.txt"
        deadline = time.time() + 30
        while time.time() < deadline and not marker.exists():
            if proc.poll() is not None:
                self.fail("holder exited before the lock")
            time.sleep(0.05)
        db_path = next(Path(data.name).rglob("memory.db"))
        locked = sqlite3.connect(db_path, timeout=0.2)
        started = time.perf_counter()
        with self.assertRaises(sqlite3.OperationalError):
            locked.execute("BEGIN IMMEDIATE")
        waited = time.perf_counter() - started
        locked.close()
        self.assertLess(waited, 2)
        completed = subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        proc.wait(timeout=20)
        ctx = build_context(data_dir=data.name, token="node-token")
        self.addCleanup(ctx.db.close)
        self.assertEqual(ctx.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(ctx.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"], 0)
        process_bank(ctx.db, "bank-b")
        self.assertEqual(ctx.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"], 1)
        self.assertEqual(ctx.db.connect().execute("SELECT status FROM tms_beliefs").fetchone()["status"], "in")
        process_bank(ctx.db, "bank-b")
        self.assertEqual(ctx.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"], 1)

    def _hold_and_release(self, hold: str, *, revoke_while_held: bool) -> dict:
        data = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(data.cleanup)
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        for key in list(env):
            if key.startswith("DSH_MEMORY") or key.startswith("M2A73_"):
                env.pop(key, None)
        worker = Path(__file__).with_name("m2a73_worker.py")
        proc = subprocess.Popen(
            [_python(), str(worker), "hold", data.name, hold],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
        )
        marker = Path(data.name) / "marker.txt"
        deadline = time.time() + 30
        while time.time() < deadline and not marker.exists():
            if proc.poll() is not None:
                self.fail("worker exited before " + hold)
            time.sleep(0.05)
        lock_observed = False
        if not revoke_while_held:
            db_path = next(Path(data.name).rglob("memory.db"))
            probe = sqlite3.connect(db_path, timeout=0.2)
            try:
                probe.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError:
                lock_observed = True
            finally:
                probe.close()
        ctx = None
        if revoke_while_held:
            ctx = build_context(data_dir=data.name, token="node-token")
            revoke_grant(ctx.db, "svc:crash", reason="before-check")
        (Path(data.name) / "release.txt").write_text("go", encoding="utf-8")
        self.assertEqual(proc.wait(timeout=30), 0)
        if ctx is None:
            ctx = build_context(data_dir=data.name, token="node-token")
        status_before = None
        historical = 0
        if not revoke_while_held:
            row = ctx.db.connect().execute("SELECT status FROM tms_beliefs").fetchone()
            status_before = None if row is None else row["status"]
            revoke_grant(ctx.db, "svc:crash", reason="after-commit")
            historical = ctx.db.connect().execute(
                "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE computed_belief='IN'"
            ).fetchone()["n"]
            process_bank(ctx.db, "bank-b")
        status = ctx.db.connect().execute("SELECT status FROM tms_beliefs").fetchone()
        out = ctx.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"]
        integrity = ctx.db.connect().execute("PRAGMA integrity_check").fetchone()[0]
        ctx.db.close()
        return {
            "status": None if status is None else status["status"],
            "status_before_reprocess": status_before,
            "out": out,
            "historical_in": historical,
            "lock_observed": lock_observed,
            "integrity": integrity,
        }
