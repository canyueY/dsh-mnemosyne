# -*- coding: utf-8 -*-
"""OS-level process kill around federation checkpoints. Not an in-process exception."""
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
from cognitive_memory.cbcc_federation import flush_notifications, process_bank
from cognitive_memory.identity import revoke_grant


class ProcessKillTests(unittest.TestCase):
    def _kill_at(self, stage: str) -> Path:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name)
        self.assertNotIn("mnemosyne memory bank", str(data).lower())
        env = os.environ.copy()
        for key in list(env):
            if key.startswith("DSH_MEMORY") or key.startswith("M2A72_"):
                env.pop(key, None)
        env["PYTHONPATH"] = "src"
        worker = Path(__file__).with_name("m2a72_crash_worker.py")
        proc = subprocess.Popen(
            [sys_executable(), str(worker), stage, str(data)],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
        )
        marker = data / "marker.txt"
        deadline = time.time() + 30
        while time.time() < deadline and not marker.exists():
            if proc.poll() is not None:
                raise AssertionError("worker exited before " + stage)
            time.sleep(0.05)
        self.assertEqual(marker.read_text(encoding="utf-8"), stage)
        if stage == "during_apply":
            self._expect_lock(data)
        completed = subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        proc.wait(timeout=20)
        return data

    def _expect_lock(self, data: Path) -> None:
        db_path = next(data.rglob("memory.db"))
        conn = sqlite3.connect(db_path, timeout=0.2)
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("BEGIN IMMEDIATE")
        finally:
            conn.close()

    def _open(self, data: Path):
        ctx = build_context(data_dir=str(data), token="node-token")
        self.addCleanup(ctx.db.close)
        return ctx.db

    def _beliefs(self, db) -> int:
        return int(db.connect().execute("SELECT COUNT(*) AS n FROM tms_beliefs").fetchone()["n"])

    def test_kill_during_apply_rolls_back_and_resume_is_single(self) -> None:
        data = self._kill_at("during_apply")
        db = self._open(data)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self._beliefs(db), 0)
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute(
            "SELECT status, home_bank_id FROM tms_beliefs"
        ).fetchone()["home_bank_id"], "bank-b")
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)

    def test_kill_after_belief_commit_keeps_one_row(self) -> None:
        data = self._kill_at("before_notify")
        db = self._open(data)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute("SELECT status FROM tms_beliefs").fetchone()["status"], "in")
        first = flush_notifications(db, "bank-b")
        second = flush_notifications(db, "bank-b")
        self.assertIn("clm-b", first["sent"])
        self.assertEqual(second["sent"], [])
        self.assertEqual(self._beliefs(db), 1)

    def test_kill_before_receive_resumes_to_one_belief(self) -> None:
        data = self._kill_at("before_receive")
        db = self._open(data)
        self.assertEqual(self._beliefs(db), 0)
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_kill_after_apply_keeps_inbox_and_one_belief(self) -> None:
        data = self._kill_at("after_apply")
        db = self._open(data)
        inbox = db.connect().execute(
            "SELECT COUNT(*) AS n FROM federation_inbox WHERE consumer_bank_id='bank-b'"
        ).fetchone()["n"]
        self.assertGreaterEqual(inbox, 1)
        self.assertEqual(self._beliefs(db), 0)
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)

    def test_kill_during_eval_then_revoke_does_not_restore_in(self) -> None:
        data = self._kill_at("during_eval")
        db = self._open(data)
        self.assertEqual(self._beliefs(db), 0)
        revoke_grant(db, "svc:crash", reason="killed")
        process_bank(db, "bank-b")
        row = db.connect().execute("SELECT status FROM tms_beliefs").fetchone()
        if row is not None:
            self.assertNotEqual(row["status"], "in")
        self.assertEqual(db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'"
        ).fetchone()["n"], 0)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_remaining_os_checkpoints(self) -> None:
        for stage, beliefs in (
            ("after_receive", 0),
            ("before_inbox", 0),
            ("after_inbox_before_commit", 0),
            ("before_eval", 0),
            ("after_belief_before_commit", 0),
            ("idle", 0),
        ):
            data = self._kill_at(stage)
            db = self._open(data)
            self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok", stage)
            self.assertEqual(self._beliefs(db), beliefs, stage)
            if stage == "after_inbox_before_commit":
                inbox = db.connect().execute("SELECT COUNT(*) AS n FROM federation_inbox").fetchone()["n"]
                self.assertEqual(inbox, 0, stage)
            process_bank(db, "bank-b")
            self.assertEqual(self._beliefs(db), 1, stage)
            self.assertEqual(db.connect().execute(
                "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'"
            ).fetchone()["n"], 0, stage)

        data = self._kill_at("after_outbox_before_commit")
        db = self._open(data)
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 0)
        first = flush_notifications(db, "bank-b")
        second = flush_notifications(db, "bank-b")
        self.assertEqual(first["sent"], ["clm-b"])
        self.assertEqual(second["sent"], [])
        self.assertEqual(self._beliefs(db), 1)

        data = self._kill_at("after_commit_unconfirmed")
        db = self._open(data)
        self.assertEqual(db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()["n"], 1)
        self.assertEqual(flush_notifications(db, "bank-b")["sent"], [])
        process_bank(db, "bank-b")
        self.assertEqual(self._beliefs(db), 1)
        self.assertEqual(db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'"
        ).fetchone()["n"], 0)


def sys_executable() -> str:
    return os.environ.get(
        "M2A72_PYTHON",
        r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe",
    )
