# -*- coding: utf-8 -*-
"""037 production rehearsal on a new copy. Does not write the live database or the original backup."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import execute_production_037, permit_sha256
from cognitive_memory.storage.production_guard import LIVE_PATH, file_identity, is_reparse_point, sha256_file

RESTORE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\restored\memory.db")
BACKUP = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\memory.backup.db")
DEST = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A762\copies\rehearsal\data\memory.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A762\rehearsal.json")
PYTHON = Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\.venv\Scripts\python.exe")
WORKER = Path(__file__).resolve().parent / "m2a762_commit_worker.py"
ROOT = Path(__file__).resolve().parents[2]
TABLES = (
    "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
    "claims", "evidences", "memory_banks", "idempotency_keys", "agent_grants",
)


def _git_head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()


def _ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _stamp() -> tuple[str, str, str]:
    from datetime import datetime, timedelta, timezone
    moment = datetime.now(timezone.utc)
    return (
        (moment + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        (moment - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        (moment + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )


def _observe(path: Path) -> dict:
    conn = _ro(path)
    try:
        migrations = [str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        indexes = [str(row[0]) for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' ORDER BY name"
        )]
        ident = file_identity(path)
        counts = {}
        for table in TABLES:
            counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        digest = hashlib.sha256()
        rows = 0
        duplicate = 0
        previous = None
        for event_id, recorded_at in conn.execute(
            "SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
        ):
            key = (recorded_at, event_id)
            if previous == key:
                duplicate += 1
            previous = key
            rows += 1
            digest.update(f"{recorded_at}\t{event_id}\n".encode())
        return {
            "migrations": migrations,
            "indexes": indexes,
            "counts": counts,
            "cursor_rows": rows,
            "cursor_duplicates": duplicate,
            "cursor_sha256": digest.hexdigest(),
            "ordered_plan": [str(row[3]) for row in conn.execute(
                "EXPLAIN QUERY PLAN SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
            )],
            "not_indexed_plan": [str(row[3]) for row in conn.execute(
                "EXPLAIN QUERY PLAN SELECT event_id, recorded_at FROM events NOT INDEXED ORDER BY recorded_at, event_id"
            )],
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "quick_check": conn.execute("PRAGMA quick_check").fetchone()[0],
            "synchronous": int(conn.execute("PRAGMA synchronous").fetchone()[0]),
            "journal_mode": str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower(),
            "index_count": int(conn.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
            ).fetchone()[0]),
            "migration_count": migrations.count("037_events_recorded_index"),
            "has_035": "035_cross_bank_dependency" in migrations,
            "has_036": "036_execution_context_and_cursor" in migrations,
            "identity": {
                "volume_serial": ident["volume_serial"],
                "file_index": int(ident["file_index"]),
                "size": int(ident["size"]),
                "links": int(ident["links"]),
                "sha256": sha256_file(path),
            },
        }
    finally:
        conn.close()


def _permit(observed: dict, operation: str, commit: str) -> tuple[dict, dict]:
    expires, start, end = _stamp()
    sql = (
        "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)"
        if operation == "apply" else "DROP INDEX idx_events_recorded"
    )
    permit = {
        "permit_id": "permit-037-" + operation,
        "expires_at": expires,
        "git_commit": commit,
        "maintenance_window": {"not_before": start, "not_after": end},
        "target_identity": observed["identity"],
        "migrations": observed["migrations"],
        "indexes": observed["indexes"],
        "sql": sql,
        "migration_id": "037_events_recorded_index",
        "operation": operation,
        "backup_sha256": sha256_file(BACKUP),
        "backup_path": str(BACKUP),
        "statement": "037_events_recorded_index",
    }
    approval = {
        "decision": "approved",
        "permit_id": permit["permit_id"],
        "permit_sha256": permit_sha256(permit),
    }
    return permit, approval


def _faults() -> dict:
    report = {
        "physical_disk_full": "NOT TESTED",
        "commit_fsync_disk_full": "NOT TESTED",
    }
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        sys.path.insert(0, str(ROOT / "tests" / "unit"))
        from test_cbcc_m2a762_production import _permit as issue
        from test_cbcc_m2a762_production import _seed

        db = base / "wal.db"
        backup = base / "backup.db"
        backup.write_bytes(b"backup-bytes")
        _seed(db)
        permit, approval = issue(db, backup)
        for suffix in ("-wal", "-shm"):
            extra = Path(str(db) + suffix)
            if extra.exists():
                extra.unlink()
        Path(str(db) + "-wal").mkdir()
        try:
            execute_production_037(db, permit, approval, observed_commit=_git_head(), audit_path=base / "wal.jsonl")
            report["wal_blocked"] = {"raised": False}
        except Exception as exc:
            report["wal_blocked"] = {
                "raised": str(exc),
                "committed": getattr(exc, "committed", None),
            }

        link = base / "link.db"
        target = base / "real.db"
        _seed(target)
        try:
            os.symlink(target, link)
            report["symlink"] = {"created": True, "reparse": is_reparse_point(link)}
            permit, approval = issue(target, backup)
            try:
                execute_production_037(link, permit, approval, observed_commit=_git_head(), audit_path=base / "link.jsonl")
                report["symlink"]["raised"] = False
            except (IsolatedMigrationError, OSError) as exc:
                report["symlink"]["raised"] = str(exc)
        except OSError as exc:
            report["symlink"] = {"created": False, "error": str(exc), "result": "NOT TESTED"}

        temp_dir = base / "temp"
        temp_dir.mkdir()
        os.chmod(temp_dir, stat.S_IREAD)
        probe = base / "temp-probe.py"
        probe.write_text(
            "import json,sys\n"
            "from pathlib import Path\n"
            "from cognitive_memory.storage.production_037 import execute_production_037\n"
            "db, permit, approval, audit, commit = sys.argv[1:6]\n"
            "try:\n"
            "    result = execute_production_037(Path(db), json.loads(Path(permit).read_text(encoding='utf-8')), json.loads(Path(approval).read_text(encoding='utf-8')), observed_commit=commit, audit_path=Path(audit))\n"
            "    print(json.dumps({'raised': False, 'committed': result['committed']}))\n"
            "except Exception as exc:\n"
            "    print(json.dumps({'raised': str(exc), 'committed': getattr(exc, 'committed', None)}))\n",
            encoding="utf-8",
        )
        temp_db = base / "temp.db"
        _seed(temp_db, rows=4000)
        permit, approval = issue(temp_db, backup)
        permit_path = base / "temp-permit.json"
        approval_path = base / "temp-approval.json"
        permit_path.write_text(json.dumps(permit), encoding="utf-8")
        approval_path.write_text(json.dumps(approval), encoding="utf-8")
        env = {key: value for key, value in os.environ.items() if not key.startswith("DSH_MEMORY")}
        env.update({"PYTHONPATH": str(ROOT / "src"), "TEMP": str(temp_dir), "TMP": str(temp_dir)})
        proc = subprocess.run(
            [str(PYTHON), str(probe), str(temp_db), str(permit_path), str(approval_path), str(base / "temp.jsonl"), _git_head()],
            env=env, capture_output=True, text=True,
        )
        report["temp_unwritable"] = {"stdout": proc.stdout.strip(), "stderr": proc.stderr[-500:]}

        kill_db = base / "kill.db"
        _seed(kill_db)
        permit, approval = issue(kill_db, backup)
        permit_path.write_text(json.dumps(permit), encoding="utf-8")
        approval_path.write_text(json.dumps(approval), encoding="utf-8")
        marker = base / "committed.marker"
        audit = base / "kill-audit.jsonl"
        proc = subprocess.Popen(
            [str(PYTHON), str(WORKER), str(kill_db), str(permit_path), str(approval_path), str(audit), _git_head(), str(marker)],
            env=env,
        )
        deadline = time.perf_counter() + 30
        while not marker.exists() and proc.poll() is None and time.perf_counter() < deadline:
            time.sleep(0.02)
        alive = proc.poll() is None
        subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True, text=True)
        proc.wait(timeout=20)
        conn = _ro(kill_db)
        report["kill_after_commit"] = {
            "alive": alive,
            "marker": marker.exists(),
            "audit": audit.read_text(encoding="utf-8") if audit.exists() else "",
            "index": conn.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='idx_events_recorded'").fetchone()[0],
            "migration": conn.execute("SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'").fetchone()[0],
            "integrity": conn.execute("PRAGMA integrity_check").fetchone()[0],
            "has_035": conn.execute("SELECT COUNT(*) FROM schema_migrations WHERE id='035_cross_bank_dependency'").fetchone()[0],
        }
        conn.close()
    return report


def main() -> int:
    commit = _git_head()
    report = {
        "live_bytes_before": LIVE_PATH.stat().st_size,
        "live_identity": file_identity(LIVE_PATH),
        "backup_bytes": BACKUP.stat().st_size,
        "faults": _faults(),
    }
    live = _ro(LIVE_PATH)
    report["live_migrations_tail"] = [str(row[0]) for row in live.execute(
        "SELECT id FROM schema_migrations ORDER BY id"
    )][-3:]
    report["live_has_037"] = live.execute(
        "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
    ).fetchone()[0]
    live.close()
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists():
        DEST.unlink()
    shutil.copy2(RESTORE, DEST)
    before = _observe(DEST)
    permit, approval = _permit(before, "apply", commit)
    approval_before = json.dumps(approval, sort_keys=True)
    started = time.perf_counter()
    applied = execute_production_037(
        DEST, permit, approval, observed_commit=commit, audit_path=DEST.parent / "audit.jsonl"
    )
    report["apply_seconds"] = round(time.perf_counter() - started, 3)
    report["apply"] = applied
    report["approval_unchanged"] = json.dumps(approval, sort_keys=True) == approval_before
    after = _observe(DEST)
    report["after"] = {
        "counts_unchanged": before["counts"] == after["counts"],
        "counts": after["counts"],
        "cursor_unchanged": before["cursor_sha256"] == after["cursor_sha256"] and after["cursor_duplicates"] == 0,
        "cursor_rows": after["cursor_rows"],
        "ordered_plan": after["ordered_plan"],
        "not_indexed_plan": after["not_indexed_plan"],
        "integrity": after["integrity"],
        "quick_check": after["quick_check"],
        "synchronous": after["synchronous"],
        "journal_mode": after["journal_mode"],
        "index_count": after["index_count"],
        "migration_count": after["migration_count"],
        "has_035": after["has_035"],
        "has_036": after["has_036"],
        "bytes": after["identity"]["size"],
        "wal_bytes": Path(str(DEST) + "-wal").stat().st_size if Path(str(DEST) + "-wal").exists() else 0,
    }
    rolled_permit, rolled_approval = _permit(after, "rollback", commit)
    report["rollback"] = execute_production_037(
        DEST, rolled_permit, rolled_approval, observed_commit=commit, audit_path=DEST.parent / "rollback-audit.jsonl"
    )
    final = _observe(DEST)
    report["rollback_state"] = {
        "index_count": final["index_count"],
        "migration_count": final["migration_count"],
        "has_035": final["has_035"],
        "has_036": final["has_036"],
        "integrity": final["integrity"],
        "quick_check": final["quick_check"],
        "counts_unchanged": final["counts"] == before["counts"],
    }
    report["live_bytes_after"] = LIVE_PATH.stat().st_size
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(str(OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
