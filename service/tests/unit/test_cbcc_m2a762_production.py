# -*- coding: utf-8 -*-
"""Production 037 rehearsal on disposable databases. Never writes the live file."""
from __future__ import annotations

import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.migrations import MIGRATIONS
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.backup_integrity_gate import content_digest
from cognitive_memory.storage.production_037 import (
    _identity_view,
    execute_production_037,
)
from cognitive_memory.storage.production_authorization import sign_permit
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    ProductionMigrationForbidden,
    file_identity,
    sha256_file,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "apply_037_production.py"
PREFIX = [
    mid for mid, _sql in MIGRATIONS[: [mid for mid, _sql in MIGRATIONS].index("034_tms_home_bank_grant_revision") + 1]
]
HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
SIGNER = Ed25519PrivateKey.generate()


def _now(offset_hours: int = 0) -> str:
    moment = datetime.now(timezone.utc) + timedelta(hours=offset_hours)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed(path: Path, rows: int = 1) -> None:
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA journal_mode=WAL").fetchone()
    conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    conn.executemany(
        "INSERT INTO schema_migrations(id, applied_at) VALUES (?, '2020-01-01T00:00:00Z')",
        [(mid,) for mid in PREFIX] + [("033_scenario_membership_object_index",)],
    )
    conn.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, recorded_at TEXT NOT NULL, payload TEXT)")
    conn.executemany(
        "INSERT INTO events(event_id, recorded_at, payload) VALUES (?, '2020-01-01T00:00:00Z', ?)",
        [(f"e{i}", "x" * 120) for i in range(rows)],
    )
    conn.commit()
    conn.close()


def _snapshot(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        ident = file_identity(path)
        return {
            "migrations": [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")],
            "indexes": [row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"
            )],
            "identity": _identity_view(path),
        }
    finally:
        conn.close()


def _is_sqlite(path: Path) -> bool:
    if not path.is_file():
        return False
    with path.open("rb") as handle:
        return handle.read(16) == b"SQLite format 3\x00"


def _freeze_backup(db: Path, dest: Path) -> None:
    src = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if dest.exists():
            dest.unlink()
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
            dst.execute("PRAGMA synchronous=FULL")
            dst.execute("PRAGMA journal_mode=WAL").fetchone()
            dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()


def _permit(path: Path, backup: Path, *, operation: str = "APPLY_037", snapshot: dict | None = None) -> tuple[dict, dict]:
    current = snapshot or _snapshot(path)
    backup_ident = file_identity(backup)
    permit = {
        "permit_id": "permit-" + path.name + "-" + operation,
        "expires_at": _now(2),
        "git_commit": HEAD,
        "maintenance_window": {"not_before": _now(-1), "not_after": _now(2)},
        "target_identity": current["identity"],
        "migrations": current["migrations"],
        "indexes": current["indexes"],
        "sql": "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)" if operation == "APPLY_037"
        else "DROP INDEX idx_events_recorded",
        "migration_id": "037_events_recorded_index",
        "operation": operation,
        "backup_sha256": sha256_file(backup),
        "backup_path": str(backup),
        "backup_recorded_at": _now(-1),
        "backup_digest": content_digest(backup) if _is_sqlite(backup) else "0" * 64,
        "backup_identity": {
            "volume_serial": backup_ident["volume_serial"],
            "file_index": int(backup_ident["file_index"]),
            "size": int(backup_ident["size"]),
        },
        "statement": "037_events_recorded_index",
    }
    approval = sign_permit(
        permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
        valid_from=_now(-1), valid_until=_now(2),
    )
    return permit, approval


def _run(path: Path, backup: Path, audit: Path, **kwargs):
    operation = kwargs.pop("operation", "APPLY_037")
    if operation == "APPLY_037" and not _is_sqlite(backup):
        _freeze_backup(path, backup)
    permit, approval = _permit(path, backup, operation=operation)
    permit.update(kwargs.pop("permit_updates", {}))
    if kwargs.pop("rehash", False):
        approval = sign_permit(
            permit, SIGNER, authorizer="rehearsal-signer", authorized_at=_now(),
            valid_from=_now(-1), valid_until=_now(2),
        )
    ledger = kwargs.pop("ledger_path", audit.parent / "ledger.db")
    return execute_production_037(
        path, permit, approval, observed_commit=HEAD, audit_path=audit, ledger_path=ledger, **kwargs
    )


def _state(path: Path) -> tuple[int, int]:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        index = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
        ).fetchone()[0]
        row = conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0]
        forbidden = conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id IN ('035_cross_bank_dependency', '036_execution_context_and_cursor')"
        ).fetchone()[0]
        return int(index), int(row), int(forbidden)
    finally:
        conn.close()


class ProductionEntryTests(unittest.TestCase):
    def test_live_path_is_refused_before_any_permit_work(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            before = LIVE_PATH.stat().st_size
            with self.assertRaises(ProductionMigrationForbidden):
                execute_production_037(
                    LIVE_PATH, {}, {}, observed_commit=HEAD, audit_path=Path(tmp) / "audit.jsonl",
                    ledger_path=Path(tmp) / "ledger.db",
                )
            self.assertEqual(LIVE_PATH.stat().st_size, before)

    def test_apply_and_rollback_need_separate_permits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            audit = base / "audit.jsonl"
            applied = _run(db, backup, audit)
            self.assertTrue(applied["committed"])
            self.assertEqual(_state(db)[:2], (1, 1))
            accepted = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(accepted[0]["phase"], "permit_accepted")
            self.assertFalse(accepted[0]["committed"])
            self.assertEqual(accepted[1]["phase"], "execution_committed")
            rolled = _run(db, backup, audit, operation="ROLLBACK_037")
            self.assertEqual(rolled["outcome"], "rolled_back")
            self.assertEqual(_state(db), (0, 0, 0))

    def test_changed_sql_requires_a_new_approval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup-bytes")
            with self.assertRaises(IsolatedMigrationError) as caught:
                _run(db, backup, base / "audit.jsonl", permit_updates={"sql": "CREATE INDEX other ON events(event_id)"})
            self.assertEqual(str(caught.exception), "signature_rejected")
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_file_replaced_before_open_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            other = base / "other.db"
            backup = base / "backup.db"
            _seed(db)
            _seed(other, rows=2)
            backup.write_bytes(b"backup-bytes")
            permit, approval = _permit(db, backup)

            def replace() -> None:
                db.unlink()
                other.replace(db)

            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD,
                    audit_path=base / "audit.jsonl", ledger_path=base / "ledger.db", before_open=replace,
                )
            self.assertEqual(str(caught.exception), "identity_changed_before_open")
            self.assertFalse(caught.exception.committed)
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_sqlite_full_before_and_during_index_rolls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for label, extra in (("before", 0), ("during", 1)):
                db = base / f"{label}.db"
                backup = base / f"{label}.bak"
                _seed(db, rows=4000)
                backup.write_bytes(b"backup-bytes")

                def prepare(conn, pages_extra=extra):
                    pages = int(conn.execute("PRAGMA page_count").fetchone()[0])
                    conn.execute(f"PRAGMA max_page_count={pages + pages_extra}")

                with self.assertRaises(IsolatedMigrationError) as caught:
                    _run(db, backup, base / f"{label}.jsonl", prepare_locked=prepare)
                self.assertFalse(caught.exception.committed)
                self.assertIn("full", str(caught.exception).lower())
                self.assertEqual(_state(db), (0, 0, 0))
                integrity = sqlite3.connect(db).execute("PRAGMA integrity_check").fetchone()[0]
                self.assertEqual(integrity, "ok")

    def test_readonly_database_does_not_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup-bytes")
            os.chmod(db, stat.S_IREAD)
            try:
                with self.assertRaises(IsolatedMigrationError) as caught:
                    _run(db, backup, base / "audit.jsonl")
                self.assertFalse(caught.exception.committed)
            finally:
                os.chmod(db, stat.S_IWRITE | stat.S_IREAD)
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_hard_link_count_is_part_of_the_permit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            link = base / "memory-link.db"
            backup = base / "backup.db"
            _seed(db)
            backup.write_bytes(b"backup-bytes")
            permit, approval = _permit(db, backup)
            os.link(db, link)
            with self.assertRaises(IsolatedMigrationError) as caught:
                execute_production_037(
                    db, permit, approval, observed_commit=HEAD, audit_path=base / "audit.jsonl",
                    ledger_path=base / "ledger.db",
                )
            self.assertEqual(str(caught.exception), "identity_mismatch")
            self.assertGreater(file_identity(db)["links"], 1)

    def test_cli_rejects_an_extra_migration_argument(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            db = base / "memory.db"
            _seed(db)
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--db", str(db), "--migration", "035_cross_bank_dependency"],
                cwd=str(ROOT),
                env={**{k: v for k, v in os.environ.items() if not k.startswith("DSH_MEMORY")}, "PYTHONPATH": str(ROOT / "src")},
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(_state(db)[:2], (0, 0))

    def test_source_does_not_call_the_full_migrator(self) -> None:
        source = (ROOT / "src" / "cognitive_memory" / "storage" / "production_037.py").read_text(encoding="utf-8")
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("apply_migrations(", source)
        self.assertNotIn("apply_migrations(", script)
        self.assertNotIn("INSERT OR IGNORE", source)


if __name__ == "__main__":
    unittest.main()
