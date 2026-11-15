# -*- coding: utf-8 -*-
"""Filesystem exhaustion on the disposable Q: VHD. Does not fill C: and does not open the live database for write."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from cognitive_memory.storage.migrations import MIGRATIONS
from cognitive_memory.storage.production_037 import execute_production_037, recover_production_037
from cognitive_memory.storage.production_authorization import sign_permit
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    file_identity,
    required_free_bytes,
    sha256_file,
    volume_free_bytes,
)
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

VOLUME = Path("Q:/")
ROOT = VOLUME / "m2a764"
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A764\volume-result.json")
BACKUP_FILE = Path(
    r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\memory.backup.db"
)
PREFIX = [
    mid for mid, _sql in MIGRATIONS[: [mid for mid, _sql in MIGRATIONS].index("034_tms_home_bank_grant_revision") + 1]
]
INDEX_SQL = "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)"


def _sizes(path: Path) -> dict:
    def one(candidate: Path) -> int:
        return candidate.stat().st_size if candidate.exists() else 0

    return {
        "db": one(path),
        "wal": one(Path(str(path) + "-wal")),
        "shm": one(Path(str(path) + "-shm")),
        "free": volume_free_bytes(path),
    }


def _seed(path: Path, rows: int) -> None:
    if path.exists():
        path.unlink()
    for suffix in ("-wal", "-shm"):
        extra = Path(str(path) + suffix)
        if extra.exists():
            extra.unlink()
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA synchronous=FULL")
    conn.execute("PRAGMA journal_mode=WAL").fetchone()
    conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    conn.executemany(
        "INSERT INTO schema_migrations(id, applied_at) VALUES (?, '2020-01-01T00:00:00Z')",
        [(mid,) for mid in PREFIX] + [("033_scenario_membership_object_index",)],
    )
    conn.execute("CREATE TABLE events (event_id TEXT PRIMARY KEY, recorded_at TEXT NOT NULL, payload TEXT NOT NULL)")
    conn.executemany(
        "INSERT INTO events(event_id, recorded_at, payload) VALUES (?, '2020-01-01T00:00:00Z', ?)",
        [(f"e{i}", "x" * 80) for i in range(rows)],
    )
    conn.execute("CREATE TABLE kept (id INTEGER PRIMARY KEY, note TEXT NOT NULL)")
    conn.execute("INSERT INTO kept(note) VALUES ('committed-before-failure')")
    conn.commit()
    conn.close()


def _reopen(path: Path) -> dict:
    conn = sqlite3.connect(path)
    try:
        sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
        journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        index = int(conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
        ).fetchone()[0])
        migration = int(conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0])
        kept = conn.execute("SELECT note FROM kept").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        return {
            "synchronous": sync,
            "journal_mode": journal,
            "index": index,
            "migration": migration,
            "kept": kept,
            "integrity": integrity,
            "quick_check": quick,
        }
    finally:
        conn.close()


def _fill_until(directory: Path, target_free: int) -> dict:
    filler = directory / "filler.bin"
    handle = filler.open("ab")
    try:
        while volume_free_bytes(directory) > target_free:
            chunk = min(1024 * 1024, volume_free_bytes(directory) - target_free)
            if chunk <= 0:
                break
            try:
                handle.write(b"\0" * int(chunk))
                handle.flush()
                os.fsync(handle.fileno())
            except OSError as exc:
                return {"stopped": str(exc), "free": volume_free_bytes(directory), "filler": filler.stat().st_size}
        return {"stopped": None, "free": volume_free_bytes(directory), "filler": filler.stat().st_size if filler.exists() else 0}
    finally:
        handle.close()


def _raw_index(path: Path) -> dict:
    before = _sizes(path)
    conn = sqlite3.connect(path)
    error = None
    commit_called = False
    commit_error = None
    during: dict = {}
    try:
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute(INDEX_SQL)
            conn.execute(
                "INSERT INTO schema_migrations(id, applied_at) VALUES ('037_events_recorded_index', '2026-11-15T00:00:00Z')"
            )
        except sqlite3.Error as exc:
            error = str(exc)
        if error is None:
            commit_called = True
            try:
                conn.commit()
            except sqlite3.Error as exc:
                commit_error = str(exc)
        during = _sizes(path)
    finally:
        conn.close()
    return {
        "before": before,
        "statement_error": error,
        "commit_called": commit_called,
        "commit_error": commit_error,
        "during_open_connection": during,
        "reopened": _reopen(path),
        "after": _sizes(path),
        "fsync_injection": "NOT TESTED",
    }


def _temp_audit() -> dict:
    import tempfile
    work = Path(tempfile.mkdtemp(prefix="m2a764-temp-"))
    db = work / "events.db"
    _seed(db, 2000)
    watched = work / "watched-temp"
    watched.mkdir()
    readonly = work / "readonly-temp"
    readonly.mkdir()
    os.chmod(readonly, 0o444)
    missing = work / "missing-temp"
    env_cases = {
        "writable": str(watched),
        "readonly": str(readonly),
        "missing": str(missing),
    }
    results = {"temp_store_default": None, "cases": {}}
    probe = sqlite3.connect(db)
    results["temp_store_default"] = int(probe.execute("PRAGMA temp_store").fetchone()[0])
    probe.close()
    for name, folder in env_cases.items():
        before = set(Path(folder).glob("*")) if Path(folder).exists() else set()
        env = os.environ.copy()
        env["TEMP"] = folder
        env["TMP"] = folder
        script = (
            "import os, sqlite3, sys\n"
            "conn = sqlite3.connect(sys.argv[1])\n"
            "conn.execute('PRAGMA synchronous=FULL')\n"
            "conn.execute('PRAGMA temp_store=FILE')\n"
            "try:\n"
            "    conn.execute(\"CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)\")\n"
            "    conn.commit()\n"
            "    print('committed')\n"
            "except Exception as exc:\n"
            "    print(type(exc).__name__ + ': ' + str(exc))\n"
            "finally:\n"
            "    conn.close()\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script, str(db)],
            env=env, capture_output=True, text=True,
        )
        after = set(Path(folder).glob("*")) if Path(folder).exists() else set()
        results["cases"][name] = {
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr[-300:],
            "new_temp_files": [path.name for path in after - before],
            "reopened": _reopen(db),
        }
        conn = sqlite3.connect(db)
        conn.execute("DROP INDEX IF EXISTS idx_events_recorded")
        conn.commit()
        conn.close()
    blocked = work / "backup-blocked"
    blocked.mkdir()
    os.chmod(blocked, 0o444)
    backup_error = None
    try:
        (blocked / "new-backup.db").write_bytes(b"x")
    except OSError as exc:
        backup_error = str(exc)
    results["backup_directory_unwritable"] = backup_error
    wal_dir = work / "wal-blocked"
    wal_dir.mkdir()
    wal_db = wal_dir / "memory.db"
    _seed(wal_db, 10)
    for suffix in ("-wal", "-shm"):
        extra = Path(str(wal_db) + suffix)
        if extra.exists():
            extra.unlink()
    Path(str(wal_db) + "-wal").mkdir()
    wal_error = None
    try:
        conn = sqlite3.connect(wal_db)
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("INSERT INTO kept(note) VALUES ('should-not-commit')")
        conn.commit()
        conn.close()
    except sqlite3.Error as exc:
        wal_error = str(exc)
    try:
        reopened = _reopen(wal_db)
    except sqlite3.Error as exc:
        reopened = {"open_error": str(exc)}
    results["wal_path_blocked"] = {"error": wal_error, "reopened": reopened}
    return results


def _production_readonly() -> dict:
    wal = Path(str(LIVE_PATH) + "-wal")
    shm = Path(str(LIVE_PATH) + "-shm")
    conn = sqlite3.connect(LIVE_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        tail = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")][-3:]
        has_037 = int(conn.execute(
            "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
        ).fetchone()[0])
        sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
        journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
    finally:
        conn.close()
    database_bytes = LIVE_PATH.stat().st_size
    backup_bytes = BACKUP_FILE.stat().st_size
    return {
        "database_bytes": database_bytes,
        "wal_bytes": wal.stat().st_size if wal.exists() else 0,
        "shm_bytes": shm.stat().st_size if shm.exists() else 0,
        "database_free": volume_free_bytes(LIVE_PATH),
        "backup_bytes": backup_bytes,
        "backup_free": volume_free_bytes(BACKUP_FILE),
        "required": required_free_bytes(database_bytes=database_bytes, backup_bytes=backup_bytes),
        "migrations_tail": tail,
        "has_037": has_037,
        "synchronous": sync,
        "journal_mode": journal,
        "identity": file_identity(LIVE_PATH),
        "backup_sha256": sha256_file(BACKUP_FILE),
    }


def _executor_space_gate() -> dict:
    from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
    from cognitive_memory.storage.production_037 import _identity_view, _observe

    db = ROOT / "space.db"
    backup = ROOT / "space-backup.db"
    _seed(db, 1500)
    backup.write_bytes(db.read_bytes())
    needed = required_free_bytes(database_bytes=db.stat().st_size, backup_bytes=backup.stat().st_size)
    filled = _fill_until(ROOT, max(0, needed // 10))
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(Path(__file__).resolve().parents[2]), text=True).strip()
    observed = _observe(db)
    identity = _identity_view(db)
    permit = {
        "permit_id": "permit-space-APPLY_037",
        "expires_at": "2026-11-15T18:00:00Z",
        "git_commit": head,
        "maintenance_window": {"not_before": "2026-11-15T00:00:00Z", "not_after": "2026-11-15T18:00:00Z"},
        "target_identity": identity,
        "migrations": observed["migrations"],
        "indexes": observed["indexes"],
        "sql": INDEX_SQL,
        "migration_id": "037_events_recorded_index",
        "operation": "APPLY_037",
        "backup_sha256": sha256_file(backup),
        "backup_path": str(backup),
        "statement": "APPLY_037",
    }
    approval = sign_permit(
        permit, Ed25519PrivateKey.generate(), authorizer="rehearsal-signer",
        authorized_at="2026-11-15T06:00:00Z", valid_from="2026-11-15T00:00:00Z",
        valid_until="2026-11-15T18:00:00Z",
    )
    ledger = ROOT / "space-ledger.db"
    try:
        execute_production_037(
            db, permit, approval, observed_commit=head,
            audit_path=ROOT / "space-audit.jsonl", ledger_path=ledger,
        )
        outcome = "ran"
    except IsolatedMigrationError as exc:
        outcome = str(exc)
    if (ROOT / "filler.bin").exists():
        (ROOT / "filler.bin").unlink()
    return {
        "needed": needed,
        "filled": filled,
        "outcome": outcome,
        "ledger_exists": ledger.exists(),
        "reopened": _reopen(db),
    }


def main() -> None:
    if not VOLUME.exists():
        raise SystemExit("test volume Q: is not mounted")
    ROOT.mkdir(exist_ok=True)
    report: dict = {"volume": str(VOLUME), "fsync_fault": "NOT TESTED"}
    db = ROOT / "events.db"
    _seed(db, 30000)
    report["seed"] = {**_sizes(db), "reopened": _reopen(db)}
    report["a1_open_then_fill"] = _fill_until(ROOT, 256 * 1024)
    report["a2_create_index_when_volume_is_low"] = _raw_index(db)
    # A6: delete the filler and reopen. Do not treat the earlier error as proof of rollback.
    filler = ROOT / "filler.bin"
    if filler.exists():
        filler.unlink()
    report["a6_after_space_released"] = {"free": volume_free_bytes(db), "reopened": _reopen(db)}
    report["repeat_commit_disk_full"] = []
    for _ in range(2):
        _seed(db, 30000)
        report["repeat_commit_disk_full"].append({
            "fill": _fill_until(ROOT, 256 * 1024),
            "attempt": _raw_index(db),
        })
        if filler.exists():
            filler.unlink()
    reader_db = ROOT / "reader.db"
    _seed(reader_db, 8000)
    reader = sqlite3.connect(reader_db)
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM events").fetchone()
    held = _fill_until(ROOT, 128 * 1024)
    writer = _raw_index(reader_db)
    reader.rollback()
    reader.close()
    if filler.exists():
        filler.unlink()
    report["b4_reader_held_then_disk_full"] = {
        "fill": held,
        "attempt": writer,
        "after_reader_released": _reopen(reader_db),
    }
    report["temp_audit"] = _temp_audit()
    report["production_readonly"] = _production_readonly()
    report["executor_space_gate"] = _executor_space_gate()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(str(OUT))


if __name__ == "__main__":
    sys.exit(main())
