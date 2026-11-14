# -*- coding: utf-8 -*-
"""SQLite readers, writers, killed waiters, and multi-bank propagation."""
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
    classify_evaluation,
    evaluate_claim,
    flush_notifications,
    process_bank,
    publish_source,
    register_dependency,
    resume_if_uncommitted,
)
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant


def _python() -> str:
    return os.environ.get(
        "M2A72_PYTHON",
        r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe",
    )


def _service_dir() -> str:
    return str(Path(__file__).resolve().parents[2])


class ConcurrencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.addCleanup(self.ctx.db.close)
        self.db = self.ctx.db
        lowered = str(self.db.path).lower()
        self.assertNotIn("mnemosyne memory bank", lowered)
        self.assertNotIn("production-backup", lowered)
        self.assertEqual(self.db.connect().execute("PRAGMA synchronous").fetchone()[0], 2)
        self.assertEqual(str(self.db.connect().execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('src','src','','{}',?,?)",
                (now, now),
            )

    def _env(self) -> dict:
        env = os.environ.copy()
        env["PYTHONPATH"] = "src"
        for key in list(env):
            if key.startswith("DSH_MEMORY") or key.startswith("M2A72_") or key.startswith("M2A73_"):
                env.pop(key, None)
        return env

    def _spawn(self, *args: str) -> subprocess.Popen:
        worker = Path(__file__).with_name("m2a74_worker.py")
        return subprocess.Popen(
            [_python(), str(worker), *args],
            cwd=_service_dir(),
            env=self._env(),
        )

    def _wait_marker(self, proc: subprocess.Popen) -> None:
        marker = Path(self.tmp.name) / "marker.txt"
        deadline = time.time() + 20
        while time.time() < deadline and not marker.exists():
            if proc.poll() is not None:
                self.fail("worker exited before marker")
            time.sleep(0.02)
        self.assertTrue(marker.exists())

    def _release(self) -> None:
        (Path(self.tmp.name) / "release.txt").write_text("go", encoding="utf-8")

    def _kill(self, proc: subprocess.Popen) -> None:
        if proc.poll() is not None:
            return
        completed = subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0 and "not found" in completed.stderr.lower():
            return
        self.assertEqual(completed.returncode, 0, completed.stderr)
        proc.wait(timeout=20)

    def _open_raw(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db.path, timeout=5)
        self.addCleanup(conn.close)
        return conn

    def test_reader_keeps_snapshot_while_writer_commits(self) -> None:
        before = self.db.connect().execute("SELECT updated_at FROM memory_banks WHERE id='src'").fetchone()[0]
        reader = self._spawn("read-hold", self.tmp.name)
        self._wait_marker(reader)
        raw = self._open_raw()
        raw.execute("UPDATE memory_banks SET updated_at='visible-after-commit' WHERE id='src'")
        raw.commit()
        fresh = sqlite3.connect(self.db.path, timeout=5)
        self.addCleanup(fresh.close)
        self.assertEqual(
            fresh.execute("SELECT updated_at FROM memory_banks WHERE id='src'").fetchone()[0],
            "visible-after-commit",
        )
        self._release()
        self.assertEqual(reader.wait(timeout=20), 0)
        self.assertEqual((Path(self.tmp.name) / "reader-snapshot.txt").read_text(encoding="utf-8"), before)
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_reader_during_open_write_does_not_see_uncommitted_row(self) -> None:
        writer = self._spawn("write-hold", self.tmp.name)
        self._wait_marker(writer)
        raw = self._open_raw()
        started = time.perf_counter()
        description = raw.execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0]
        waited = time.perf_counter() - started
        self.assertNotEqual(description, "uncommitted-a")
        self.assertLess(waited, 2)
        self._release()
        self.assertEqual(writer.wait(timeout=20), 0)
        self.assertEqual(
            self.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0],
            "committed-a",
        )
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_checkpoint_modes_report_busy_while_a_reader_is_open(self) -> None:
        raw = self._open_raw()
        raw.execute("UPDATE memory_banks SET description='checkpoint-row' WHERE id='src'")
        raw.commit()
        reader = self._spawn("read-hold", self.tmp.name)
        self._wait_marker(reader)
        observed = {}
        for mode in ("PASSIVE", "FULL", "RESTART", "TRUNCATE"):
            row = raw.execute(f"PRAGMA wal_checkpoint({mode})").fetchone()
            wal = Path(str(self.db.path) + "-wal")
            observed[mode] = {
                "busy": int(row[0]),
                "log": int(row[1]),
                "checkpointed": int(row[2]),
                "wal_bytes": wal.stat().st_size if wal.exists() else 0,
            }
        self.assertEqual(str(raw.execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")
        self.assertEqual(int(raw.execute("PRAGMA synchronous").fetchone()[0]), 2)
        blocked = [mode for mode, item in observed.items() if mode != "PASSIVE" and item["busy"] > 0]
        self.assertTrue(blocked, observed)
        self._release()
        self.assertEqual(reader.wait(timeout=20), 0)
        again = raw.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        self.assertEqual(int(again[0]), 0, again)
        self.db.close()
        reopened = build_context(data_dir=self.tmp.name, token="node-token")
        self.addCleanup(reopened.db.close)
        self.assertEqual(
            reopened.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0],
            "checkpoint-row",
        )
        self.assertEqual(reopened.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.checkpoint_report = observed

    def test_killed_waiter_does_not_commit_and_holder_can_finish(self) -> None:
        holder = self._spawn("write-hold", self.tmp.name)
        self._wait_marker(holder)
        waiter = self._spawn("write-wait", self.tmp.name)
        time.sleep(0.3)
        self.assertIsNone(waiter.poll())
        self.assertFalse((Path(self.tmp.name) / "waiter-result.txt").exists())
        self._kill(waiter)
        self.assertFalse((Path(self.tmp.name) / "waiter-result.txt").exists())
        self._release()
        self.assertEqual(holder.wait(timeout=20), 0)
        description = self.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0]
        self.assertEqual(description, "committed-a")
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_killing_the_holder_lets_the_waiter_acquire_the_lock(self) -> None:
        holder = self._spawn("write-hold", self.tmp.name)
        self._wait_marker(holder)
        waiter = self._spawn("write-wait", self.tmp.name)
        time.sleep(0.3)
        self.assertIsNone(waiter.poll())
        self._kill(holder)
        self.assertEqual(waiter.wait(timeout=20), 0)
        self.assertEqual((Path(self.tmp.name) / "waiter-result.txt").read_text(encoding="utf-8"), "committed-b")
        self.assertEqual(
            self.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0],
            "committed-b",
        )
        self.assertNotIn(
            "uncommitted-a",
            self.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0],
        )
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_killing_the_waiter_as_the_lock_is_released_leaves_one_commit(self) -> None:
        holder = self._spawn("write-hold", self.tmp.name)
        self._wait_marker(holder)
        waiter = self._spawn("write-wait", self.tmp.name)
        time.sleep(0.3)
        self._release()
        time.sleep(0.02)
        if waiter.poll() is None:
            self._kill(waiter)
        else:
            self.assertEqual(waiter.wait(timeout=20), 0)
        self.assertEqual(holder.wait(timeout=20), 0)
        description = self.db.connect().execute(
            "SELECT description FROM memory_banks WHERE id='src'"
        ).fetchone()[0]
        self.assertIn(description, {"committed-a", "committed-b"})
        self.assertNotEqual(description, "uncommitted-a")
        result = Path(self.tmp.name) / "waiter-result.txt"
        if not result.exists():
            self.assertEqual(description, "committed-a")
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_repeated_kill_rounds_leave_one_committed_description(self) -> None:
        for _ in range(3):
            (Path(self.tmp.name) / "marker.txt").unlink(missing_ok=True)
            (Path(self.tmp.name) / "release.txt").unlink(missing_ok=True)
            (Path(self.tmp.name) / "waiter-result.txt").unlink(missing_ok=True)
            (Path(self.tmp.name) / "writer-result.txt").unlink(missing_ok=True)
            holder = self._spawn("write-hold", self.tmp.name)
            self._wait_marker(holder)
            waiter = self._spawn("write-wait", self.tmp.name)
            time.sleep(0.2)
            self._kill(waiter)
            self._release()
            self.assertEqual(holder.wait(timeout=20), 0)
        self.assertEqual(
            self.db.connect().execute("SELECT description FROM memory_banks WHERE id='src'").fetchone()[0],
            "committed-a",
        )
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM memory_banks WHERE id='src'").fetchone()[0], 1)
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_parallel_consumers_propagate_and_isolate_a_revoked_grant(self) -> None:
        counts = {}
        for banks in (10, 50, 100):
            data = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
            self.addCleanup(data.cleanup)
            counts[banks] = self._propagate(Path(data.name), banks)
        self.parallel_counts = counts

    def _propagate(self, data: Path, banks: int) -> dict:
        ctx = build_context(data_dir=str(data), token="node-token")
        db = ctx.db
        now = "2026-11-14T00:00:00Z"
        bank_ids = [f"bank-{i}" for i in range(banks)]
        with db.transaction() as conn:
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('src','src','','{}',?,?)",
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES ('evd','src','synthetic','','fp','partial','','','t','support',
                         'unverified','{}','[]','{}',?,?)
                """,
                (now, now),
            )
            for bank in bank_ids:
                conn.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?,?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
                conn.execute(
                    """
                    INSERT INTO claims(
                      id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                      verification_status, scope_json, created_at, updated_at
                    ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                    """,
                    ("clm-" + bank, bank, "h-" + bank, now, now),
                )
        register_agent(db, agent_id="svc:all", display_name="all", metadata={"principal_type": "service"})
        register_agent(db, agent_id="svc:zero", display_name="zero", metadata={"principal_type": "service"})
        issue_grant(
            db, "svc:all", permissions=["memory.read", "memory.write"],
            banks=["src", *bank_ids[1:]], expires_in_sec=600,
        )
        issue_grant(
            db, "svc:zero", permissions=["memory.read", "memory.write"],
            banks=["src", bank_ids[0]], expires_in_sec=600,
        )
        publish_source(
            db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=1, lifecycle="active", belief="available", event_sequence=1,
        )
        register_dependency(
            db, agent_id="svc:zero", consumer_bank_id=bank_ids[0], consumer_instance_id="clm-" + bank_ids[0],
            source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="dep-0",
        )
        for bank in bank_ids[1:]:
            register_dependency(
                db, agent_id="svc:all", consumer_bank_id=bank, consumer_instance_id="clm-" + bank,
                source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
                dependency_group_id="g1", idempotency_key="dep-" + bank,
            )
        db.close()
        procs = [self._spawn_in(data, "process", bank) for bank in bank_ids]
        codes = [proc.wait(timeout=180) for proc in procs]
        self.assertEqual(codes, [0] * banks)
        ctx = build_context(data_dir=str(data), token="node-token")
        db = ctx.db
        self.assertEqual(db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='in'").fetchone()["n"], banks)
        self.assertEqual(db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'").fetchone()["n"], 0)
        self.assertEqual(db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"], 0)
        self.assertEqual(db.connect().execute("SELECT COUNT(*) AS n FROM evidences").fetchone()["n"], 1)
        mismatch = db.connect().execute(
            """
            SELECT COUNT(*) AS n FROM tms_beliefs b JOIN claims c ON c.id=b.node_id
            WHERE b.home_bank_id != c.bank_id
            """
        ).fetchone()["n"]
        self.assertEqual(mismatch, 0)
        revoke_grant(db, "svc:zero", reason="isolated")
        publish_source(
            db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=3, lifecycle="active", belief="available", event_sequence=3,
        )
        db.close()
        again = [self._spawn_in(data, "process", bank) for bank in bank_ids]
        self.assertEqual([proc.wait(timeout=180) for proc in again], [0] * banks)
        ctx = build_context(data_dir=str(data), token="node-token")
        db = ctx.db
        zero = db.connect().execute(
            "SELECT status FROM tms_beliefs WHERE node_id=?",
            ("clm-" + bank_ids[0],),
        ).fetchone()["status"]
        others = db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='in' AND home_bank_id!=?",
            (bank_ids[0],),
        ).fetchone()["n"]
        self.assertEqual(zero, "unknown")
        self.assertEqual(others, banks - 1)
        self.assertEqual(db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"], 0)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        notices = db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"]
        db.close()
        return {"beliefs": banks, "notices": int(notices)}

    def _spawn_in(self, data: Path, mode: str, bank: str) -> subprocess.Popen:
        worker = Path(__file__).with_name("m2a74_worker.py")
        return subprocess.Popen(
            [_python(), str(worker), mode, str(data), bank],
            cwd=_service_dir(),
            env=self._env(),
        )

    def test_two_workers_on_one_claim_leave_one_belief_and_one_notice(self) -> None:
        self._seed_claim()
        self.db.close()
        first = self._spawn("process", self.tmp.name, "bank-b")
        second = self._spawn("process", self.tmp.name, "bank-b")
        self.assertEqual(first.wait(timeout=30), 0)
        self.assertEqual(second.wait(timeout=30), 0)
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = ctx.db
        self.addCleanup(self.db.close)
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"], 1)
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_justifications WHERE conclusion_id='clm-b'"
        ).fetchone()["n"], 1)
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 1)
        inbox = self.db.connect().execute(
            "SELECT event_id, consumer_bank_id, COUNT(*) AS n FROM federation_inbox GROUP BY event_id, consumer_bank_id HAVING n>1"
        ).fetchall()
        self.assertEqual(inbox, [])
        flushers = [self._spawn("process", self.tmp.name, "bank-b", "flush") for _ in range(2)]
        self.db.close()
        self.assertEqual([proc.wait(timeout=30) for proc in flushers], [0, 0])
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = ctx.db
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 1)

    def test_commit_unknown_worker_does_not_retry(self) -> None:
        self._seed_claim()
        evaluate_claim(
            self.db, "clm-b", home_bank_id="bank-b", reason="seed",
            expected_revision=None, idempotency_key="same-key",
        )
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM idempotency_keys WHERE key='same-key'")
        state = classify_evaluation(
            self.db, home_bank_id="bank-b", claim_id="clm-b", idempotency_key="same-key",
        )
        self.assertEqual(state["state"], "COMMIT_UNKNOWN")
        recovered = resume_if_uncommitted(
            self.db, "clm-b", home_bank_id="bank-b", reason="seed",
            expected_revision=None, idempotency_key="same-key",
        )
        self.assertFalse(recovered["retried"])
        process_bank(self.db, "bank-b")
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'").fetchone()["n"], 1)

    def test_one_consumer_failure_does_not_roll_back_another(self) -> None:
        self._seed_claim()
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('bank-c','bank-c','','{}',?,?)",
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES ('evd-c','src','synthetic','','fp-c','partial','','','t','support',
                         'unverified','{}','[]','{}',?,?)
                """,
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES ('clm-c','bank-c','v1','{}','','h-c','proposed','unverified','{}',?,?)
                """,
                (now, now),
            )
        issue_grant(
            self.db, "svc:one", permissions=["memory.read", "memory.write"],
            banks=["src", "bank-b", "bank-c"], expires_in_sec=600,
        )
        publish_source(
            self.db, source_bank_id="src", source_object_ref="evd-c", source_object_type="evidence",
            revision=1, lifecycle="active", belief="available", event_sequence=1,
        )
        register_dependency(
            self.db, agent_id="svc:one", consumer_bank_id="bank-c", consumer_instance_id="clm-c",
            source_bank_id="src", source_object_ref="evd-c", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="dep-c",
        )
        process_bank(self.db, "bank-c")
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-c'").fetchone()["status"], "in")
        blocked = evaluate_claim(
            self.db, "clm-b", home_bank_id="bank-b", reason="budget",
            expected_revision=None, idempotency_key="budget-b", budget_leaves=0,
        )
        self.assertEqual(blocked["evaluation_status"], "BUDGET_EXCEEDED")
        self.assertIsNone(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-b'").fetchone())
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-c'").fetchone()["status"], "in")
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM source_head WHERE source_object_ref='evd'")
        process_bank(self.db, "bank-b")
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-b'").fetchone()["status"], "unknown")
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-c'").fetchone()["status"], "in")
        self.assertEqual(self.db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'").fetchone()["n"], 0)
        publish_source(
            self.db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=4, lifecycle="active", belief="available", event_sequence=4,
        )
        with self.assertRaises(Exception):
            evaluate_claim(
                self.db, "clm-b", home_bank_id="bank-b", reason="notify",
                expected_revision=None, idempotency_key="notify-b", crash_at="before_notify",
            )
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-b'").fetchone()["status"], "in")
        first = flush_notifications(self.db, "bank-b")
        second = flush_notifications(self.db, "bank-b")
        self.assertEqual(first["sent"], ["clm-b"])
        self.assertEqual(second["sent"], [])
        self.assertEqual(self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-c'").fetchone()["status"], "in")

    def _seed_claim(self) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('bank-b','bank-b','','{}',?,?)",
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES ('evd','src','synthetic','','fp','partial','','','t','support',
                         'unverified','{}','[]','{}',?,?)
                """,
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES ('clm-b','bank-b','v1','{}','','h-b','proposed','unverified','{}',?,?)
                """,
                (now, now),
            )
        register_agent(self.db, agent_id="svc:one", display_name="one", metadata={"principal_type": "service"})
        issue_grant(
            self.db, "svc:one", permissions=["memory.read", "memory.write"],
            banks=["src", "bank-b"], expires_in_sec=600,
        )
        publish_source(
            self.db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=1, lifecycle="active", belief="available", event_sequence=1,
        )
        register_dependency(
            self.db, agent_id="svc:one", consumer_bank_id="bank-b", consumer_instance_id="clm-b",
            source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="dep-b",
        )
