# -*- coding: utf-8 -*-
"""M2-A.7.7.2 fault injection. Disposable databases only. No production connection."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from cognitive_memory.storage.backup_integrity_gate import content_digest, enforce_backup_gate
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import execute_production_037, sqlite_handle_identity
from cognitive_memory.storage.production_change_review import (
    LIVE_PRODUCTION_MODE,
    PRODUCTION_EXECUTION_APPROVED,
)
from cognitive_memory.storage.production_guard import file_identity, sha256_file
from test_cbcc_m2a762_production import HEAD, _freeze_backup, _permit, _seed, _state

ROOT = Path(__file__).resolve().parents[2]
CHILD = ROOT / "tests" / "perf" / "m2a772_restore_child.py"
PYTHON = sys.executable


def _note(name: str, payload: dict) -> None:
    dest = os.environ.get("M2A772_NOTES")
    if not dest:
        return
    path = Path(dest)
    current = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    current[name] = payload
    path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")


def _pragma(path: Path, name: str) -> str:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        try:
            return str(conn.execute("PRAGMA " + name).fetchone()[0])
        except sqlite3.DatabaseError as exc:
            return "DatabaseError:" + str(exc)
    finally:
        conn.close()


def _flip(raw: bytes, offset: int) -> bytes:
    blob = bytearray(raw)
    blob[offset] ^= 0xFF
    return bytes(blob)


def _classify(source: Path, restored: Path) -> str:
    """RESTORE_VALID only when the copy is complete and matches the source digest."""
    if not restored.is_file() or restored.stat().st_size == 0:
        return "RESTORE_INCOMPLETE"
    quick = _pragma(restored, "quick_check")
    integrity = _pragma(restored, "integrity_check")
    if quick != "ok" or integrity != "ok":
        return "RESTORE_INCOMPLETE"
    try:
        digest = content_digest(restored, immutable=True)
    except (sqlite3.Error, OSError):
        return "RESTORE_INCOMPLETE"
    if digest != content_digest(source, immutable=True):
        return "RESTORE_INCOMPLETE"
    return "RESTORE_VALID"


class FaultInjectionTests(unittest.TestCase):
    def test_e06_quick_check_only_corruption_is_not_constructible(self) -> None:
        """SQLite 3.40.1: quick_check is a subset. A both-fail page is not E06."""
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            good = base / "good.db"
            _seed(good, rows=40)
            raw = good.read_bytes()
            counts = {"both": 0, "integrity_only": 0, "quick_only": 0, "neither": 0}
            integrity_sample = None
            both_sample = None
            for offset in range(0, len(raw), 64):
                damaged = base / "scan.db"
                damaged.write_bytes(_flip(raw, offset))
                quick = _pragma(damaged, "quick_check")
                integrity = _pragma(damaged, "integrity_check")
                quick_bad = quick != "ok"
                integrity_bad = integrity != "ok"
                if quick_bad and integrity_bad:
                    counts["both"] += 1
                    both_sample = (offset, quick, integrity)
                elif integrity_bad and not quick_bad:
                    counts["integrity_only"] += 1
                    integrity_sample = (offset, quick, integrity)
                elif quick_bad and not integrity_bad:
                    counts["quick_only"] += 1
                else:
                    counts["neither"] += 1
            self.assertEqual(counts["quick_only"], 0, counts)
            self.assertGreater(counts["both"], 0)
            self.assertIsNotNone(integrity_sample)
            self.assertIsNotNone(both_sample)
            self.assertEqual(integrity_sample[1], "ok")
            self.assertNotEqual(integrity_sample[2], "ok")
            self.assertNotEqual(both_sample[1], "ok")
            self.assertNotEqual(both_sample[2], "ok")
            self.assertEqual(sqlite3.sqlite_version, "3.40.1")

            db = base / "memory.db"
            backup = base / "integrity-only.db"
            _seed(db, rows=40)
            _freeze_backup(db, backup)
            permit, _approval = _permit(db, backup)
            raw_backup = backup.read_bytes()
            chosen = None
            for offset in range(0, len(raw_backup), 64):
                trial = base / "trial.db"
                trial.write_bytes(_flip(raw_backup, offset))
                if _pragma(trial, "quick_check") == "ok" and _pragma(trial, "integrity_check") != "ok":
                    chosen = offset
                    break
            self.assertIsNotNone(chosen)
            backup.write_bytes(_flip(raw_backup, chosen))
            self.assertEqual(_pragma(backup, "quick_check"), "ok")
            self.assertNotEqual(_pragma(backup, "integrity_check"), "ok")
            from cognitive_memory.storage.production_authorization import sign_permit
            from test_cbcc_m2a762_production import SIGNER, _now

            permit["backup_sha256"] = sha256_file(backup)
            ident = file_identity(backup)
            permit["backup_identity"] = {
                "volume_serial": ident["volume_serial"],
                "file_index": int(ident["file_index"]),
                "size": int(ident["size"]),
            }
            approval = sign_permit(
                permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
                valid_from=_now(-1), valid_until=_now(2),
            )
            before = _state(db)
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "backup_not_restorable")
            self.assertEqual(caught.exception.durable["quick_check"], "ok")
            self.assertNotEqual(caught.exception.durable["integrity"], "ok")
            self.assertFalse((base / "ledger.db").exists())
            self.assertEqual(_state(db), before)
            self.assertEqual(LIVE_PRODUCTION_MODE, "closed")
            self.assertIs(PRODUCTION_EXECUTION_APPROVED, False)
            _note("e06", {
                "sqlite": sqlite3.sqlite_version,
                "counts": counts,
                "integrity_only": list(integrity_sample),
                "both": [both_sample[0], both_sample[1][:80], both_sample[2][:80]],
                "executor": str(caught.exception),
                "quick_on_rejected": caught.exception.durable["quick_check"],
                "integrity_on_rejected": caught.exception.durable["integrity"],
                "ledger": False,
            })

    def test_e13_taskkill_during_backup_api(self) -> None:
        outcomes = {}
        stages = (
            "before_init",
            "after_connect",
            "during",
            "after_backup",
            "after_close",
            "after_integrity",
        )
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source.db"
            _seed(source, rows=2)
            conn = sqlite3.connect(source)
            try:
                conn.execute("CREATE TABLE payload(b BLOB)")
                conn.executemany(
                    "INSERT INTO payload(b) VALUES (?)",
                    [(os.urandom(200_000),) for _ in range(20)],
                )
                conn.commit()
            finally:
                conn.close()
            source_sha = sha256_file(source)
            for stage in stages:
                with self.subTest(stage=stage):
                    work = base / stage
                    work.mkdir()
                    dest = work / "restored.db"
                    ready = work / "ready.json"
                    proc = subprocess.Popen(
                        [PYTHON, str(CHILD), stage, str(source), str(dest), str(ready)],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                    )
                    deadline = time.time() + 20
                    while time.time() < deadline and not ready.exists():
                        if proc.poll() is not None:
                            break
                        time.sleep(0.05)
                    self.assertTrue(ready.exists(), "child exited before the kill point: " + str(proc.poll()))
                    marker = json.loads(ready.read_text(encoding="utf-8"))
                    self.assertIsNone(proc.poll())
                    killed = subprocess.run(
                        ["taskkill", "/F", "/PID", str(proc.pid)],
                        capture_output=True,
                        text=True,
                    )
                    proc.wait(timeout=15)
                    self.assertIsNotNone(proc.poll())
                    self.assertEqual(killed.returncode, 0, killed.stderr)
                    self.assertNotEqual(proc.returncode, 0)
                    outcome = _classify(source, dest)
                    if stage == "during":
                        self.assertTrue(marker.get("inside_api"))
                        self.assertFalse(marker.get("backup_returned"))
                        self.assertGreater(int(marker.get("remaining", 0)), 0)
                        self.assertEqual(outcome, "RESTORE_INCOMPLETE")
                    else:
                        self.assertIn(outcome, ("RESTORE_INCOMPLETE", "RESTORE_VALID"))
                    if outcome != "RESTORE_VALID":
                        self.assertEqual(outcome, "RESTORE_INCOMPLETE")
                    self.assertEqual(sha256_file(source), source_sha)
                    self.assertFalse((work / "ledger.db").exists())
                    try:
                        shutil.rmtree(work)
                    except OSError as exc:
                        self.fail("cleanup failed, stop: " + str(exc))
                    self.assertFalse(work.exists())
                    outcomes[stage] = {
                        "killed": proc.returncode,
                        "taskkill": killed.returncode,
                        "marker": marker,
                        "outcome": outcome,
                        "wal": (dest.with_suffix(dest.suffix + "-wal")).exists(),
                        "shm": (dest.with_suffix(dest.suffix + "-shm")).exists(),
                    }
        _note("e13", outcomes)

    def test_e15_intact_databases_with_different_digests_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "memory.db"
            other = base / "other.db"
            backup = base / "backup.db"
            _seed(target, rows=3)
            _seed(other, rows=9)
            _freeze_backup(target, backup)
            self.assertEqual(_pragma(target, "quick_check"), "ok")
            self.assertEqual(_pragma(target, "integrity_check"), "ok")
            self.assertEqual(_pragma(other, "quick_check"), "ok")
            self.assertEqual(_pragma(other, "integrity_check"), "ok")
            digest_a = content_digest(backup, immutable=True)
            digest_b = content_digest(other, immutable=True)
            self.assertNotEqual(digest_a, digest_b)
            self.assertNotEqual(sha256_file(backup), sha256_file(other))
            permit, approval = _permit(target, backup)
            before = _state(target)
            backup_sha = sha256_file(backup)

            def plant(restored: Path) -> None:
                restored.write_bytes(other.read_bytes())

            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    target, permit, approval, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db",
                    after_restore_file=plant,
                )
            self.assertEqual(str(caught.exception), "backup_restore_mismatch")
            self.assertFalse((base / "ledger.db").exists())
            self.assertEqual(_state(target), before)
            self.assertEqual(sha256_file(backup), backup_sha)
            self.assertEqual(list(base.glob("restore-proof-*")), [])

    def test_c_residual_swap_during_first_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            target = base / "memory.db"
            other = base / "other.db"
            backup = base / "backup.db"
            _seed(target, rows=3)
            _seed(other, rows=11)
            _freeze_backup(target, backup)
            original = backup.read_bytes()
            foreign = other.read_bytes()
            permit, _approval = _permit(target, backup)
            identity_before = file_identity(backup)
            notes = []

            def swap_away_and_back(index: int, handle) -> None:
                if index != 0:
                    return
                notes.append({
                    "volume_serial": identity_before["volume_serial"],
                    "file_index": identity_before["file_index"],
                    "size": identity_before["size"],
                    "handle": str(handle),
                })
                try:
                    backup.write_bytes(foreign)
                    notes.append("replaced")
                except OSError as exc:
                    notes.append("replace_blocked:" + str(getattr(exc, "winerror", exc.errno)))
                try:
                    backup.write_bytes(original)
                    notes.append("restored")
                except OSError as exc:
                    notes.append("restore_blocked:" + str(getattr(exc, "winerror", exc.errno)))

            try:
                result = enforce_backup_gate(
                    target=target,
                    backup=backup,
                    expected_sha256=permit["backup_sha256"],
                    expected_digest=permit["backup_digest"],
                    backup_identity=permit["backup_identity"],
                    identify_open=sqlite_handle_identity,
                    during_first_read=swap_away_and_back,
                )
            except IsolatedMigrationError as exc:
                result = None
                self.assertIn(str(exc), {
                    "backup_sha256_mismatch",
                    "backup_identity_mismatch",
                    "backup_digest_mismatch",
                    "backup_changed",
                    "backup_not_restorable",
                    "backup_restore_mismatch",
                })
                notes.append("rejected:" + str(exc))
            if result is not None:
                self.assertEqual(result["digest"], content_digest(backup, immutable=True))
                self.assertNotEqual(result["digest"], content_digest(other, immutable=True))
                self.assertEqual(result["sha256"], sha256_file(backup))
                notes.append("consistent_original")
            self.assertTrue(any(str(item).startswith(("replaced", "replace_blocked")) for item in notes))
            left = []

            def leave_foreign(index: int, handle) -> None:
                if index != 0:
                    return
                try:
                    backup.write_bytes(foreign)
                    left.append("replaced")
                except OSError as exc:
                    left.append("blocked:" + str(getattr(exc, "winerror", exc.errno)))

            with self.assertRaises(IsolatedMigrationError) as caught:
                enforce_backup_gate(
                    target=target,
                    backup=backup,
                    expected_sha256=permit["backup_sha256"],
                    expected_digest=permit["backup_digest"],
                    backup_identity=permit["backup_identity"],
                    identify_open=sqlite_handle_identity,
                    during_first_read=leave_foreign,
                )
            self.assertIn(str(caught.exception), {
                "backup_sha256_mismatch",
                "backup_identity_mismatch",
                "backup_digest_mismatch",
                "backup_changed",
                "backup_not_restorable",
            })
            left.append(str(caught.exception))
            self.assertFalse((base / "ledger.db").exists())
            self.assertEqual(_state(target), (0, 0, 0))
            backup.write_bytes(original)
            self.assertEqual(sha256_file(backup), permit["backup_sha256"])
            (base / "race-notes.json").write_text(
                json.dumps({"swap_back": notes, "leave_foreign": left}, ensure_ascii=False),
                encoding="utf-8",
            )
