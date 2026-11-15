# -*- coding: utf-8 -*-
"""Full 037 rehearsal on a new copy of the 20261115 backup. Live database stays read-only."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cognitive_memory.storage.permit_ledger import PermitError, PermitLedger
from cognitive_memory.storage.production_037 import (
    _identity_view,
    execute_production_037,
    recover_production_037,
)
from cognitive_memory.storage.production_authorization import sign_permit
from cognitive_memory.storage.production_guard import (
    LIVE_PATH,
    file_identity,
    required_free_bytes,
    sha256_file,
    volume_free_bytes,
)

RESTORE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\restored\memory.db")
BACKUP = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup\20261115T043900Z\memory.backup.db")
DEST = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A763\copies\rehearsal\data\memory.db")
OUT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A763\rehearsal.json")
ROOT = Path(__file__).resolve().parents[2]
TABLES = (
    "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
    "claims", "evidences", "memory_banks", "idempotency_keys", "agent_grants",
)


def _stamp(hours: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _head() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()


def _observe(path: Path) -> dict:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        indexes = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index' ORDER BY name")]
        counts = {
            table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in TABLES
        }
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
            "ordered_plan": [row[3] for row in conn.execute(
                "EXPLAIN QUERY PLAN SELECT event_id, recorded_at FROM events ORDER BY recorded_at, event_id"
            )],
            "not_indexed_plan": [row[3] for row in conn.execute(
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
            "identity": _identity_view(path),
        }
    finally:
        conn.close()


def _permit(observed: dict, operation: str, commit: str, signer: Ed25519PrivateKey) -> tuple[dict, dict]:
    sql = (
        "CREATE INDEX idx_events_recorded ON events(recorded_at, event_id)"
        if operation == "APPLY_037" else "DROP INDEX idx_events_recorded"
    )
    permit = {
        "permit_id": "permit-763-" + operation,
        "expires_at": _stamp(2),
        "git_commit": commit,
        "maintenance_window": {"not_before": _stamp(-1), "not_after": _stamp(2)},
        "target_identity": observed["identity"],
        "migrations": observed["migrations"],
        "indexes": observed["indexes"],
        "sql": sql,
        "migration_id": "037_events_recorded_index",
        "operation": operation,
        "backup_sha256": sha256_file(BACKUP),
        "backup_path": str(BACKUP),
        "statement": operation,
    }
    approval = sign_permit(
        permit, signer, authorizer="rehearsal-signer", authorized_at=_stamp(0),
        valid_from=_stamp(-1), valid_until=_stamp(2),
    )
    return permit, approval


def main() -> None:
    commit = _head()
    signer = Ed25519PrivateKey.generate()
    live = sqlite3.connect(LIVE_PATH.resolve().as_uri() + "?mode=ro", uri=True)
    live_tail = [row[0] for row in live.execute("SELECT id FROM schema_migrations ORDER BY id")][-3:]
    live_037 = live.execute(
        "SELECT COUNT(*) FROM schema_migrations WHERE id='037_events_recorded_index'"
    ).fetchone()[0]
    live.close()
    report = {
        "live_bytes_before": LIVE_PATH.stat().st_size,
        "live_identity": file_identity(LIVE_PATH),
        "live_migrations_tail": live_tail,
        "live_has_037": live_037,
        "backup_bytes": BACKUP.stat().st_size,
        "physical_disk_full": "NOT TESTED",
        "commit_fsync_disk_full": "NOT TESTED",
        "temp_directory_unwritable": "NOT TESTED",
        "wal_growth_limited": "NOT TESTED",
    }
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.exists():
        DEST.unlink()
    shutil.copy2(RESTORE, DEST)
    before = _observe(DEST)
    report["space"] = {
        "free": volume_free_bytes(DEST),
        "required": required_free_bytes(database_bytes=before["identity"]["size"], backup_bytes=BACKUP.stat().st_size),
        "database_bytes": before["identity"]["size"],
        "backup_bytes": BACKUP.stat().st_size,
    }
    permit, approval = _permit(before, "APPLY_037", commit, signer)
    ledger = DEST.parent / "ledger.db"
    if ledger.exists():
        ledger.unlink()
    approval_text = json.dumps(approval, sort_keys=True)
    started = time.perf_counter()
    applied = execute_production_037(
        DEST, permit, approval, observed_commit=commit,
        audit_path=DEST.parent / "audit.jsonl", ledger_path=ledger,
    )
    report["apply_seconds"] = round(time.perf_counter() - started, 3)
    report["apply"] = applied
    report["approval_unchanged"] = json.dumps(approval, sort_keys=True) == approval_text
    after = _observe(DEST)
    try:
        PermitLedger(ledger).claim(permit["permit_id"], PermitLedger(ledger).get(permit["permit_id"])["permit_sha256"])
        report["second_claim"] = "consumed"
    except PermitError as exc:
        report["second_claim"] = str(exc)
    conn = sqlite3.connect(ledger)
    conn.execute("UPDATE permit_consumption SET state='EXECUTING' WHERE permit_id=?", (permit["permit_id"],))
    conn.commit()
    conn.close()
    report["recovery"] = recover_production_037(
        DEST, ledger, permit["permit_id"], DEST.parent / "recovery.jsonl",
    )
    reconciled = _observe(DEST)
    report["after_recovery"] = {
        "index_count": reconciled["index_count"],
        "migration_count": reconciled["migration_count"],
        "cursor_sha256": reconciled["cursor_sha256"],
        "cursor_rows": reconciled["cursor_rows"],
        "cursor_duplicates": reconciled["cursor_duplicates"],
    }
    rolled_permit, rolled_approval = _permit(reconciled, "ROLLBACK_037", commit, signer)
    report["rollback"] = execute_production_037(
        DEST, rolled_permit, rolled_approval, observed_commit=commit,
        audit_path=DEST.parent / "rollback.jsonl", ledger_path=ledger,
    )
    final = _observe(DEST)
    report["final"] = {
        "counts_unchanged": final["counts"] == before["counts"],
        "counts": final["counts"],
        "cursor_unchanged": final["cursor_sha256"] == before["cursor_sha256"],
        "cursor_rows": after["cursor_rows"],
        "cursor_duplicates": after["cursor_duplicates"],
        "ordered_plan": after["ordered_plan"],
        "not_indexed_plan": after["not_indexed_plan"],
        "integrity": final["integrity"],
        "quick_check": final["quick_check"],
        "synchronous": final["synchronous"],
        "journal_mode": final["journal_mode"],
        "index_count": final["index_count"],
        "migration_count": final["migration_count"],
        "has_035": final["has_035"],
        "has_036": final["has_036"],
        "applied_index_count": after["index_count"],
        "applied_migration_count": after["migration_count"],
        "applied_has_035": after["has_035"],
        "applied_has_036": after["has_036"],
        "applied_integrity": after["integrity"],
        "applied_quick_check": after["quick_check"],
        "applied_synchronous": after["synchronous"],
        "applied_journal": after["journal_mode"],
    }
    report["live_bytes_after"] = LIVE_PATH.stat().st_size
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(str(OUT))


if __name__ == "__main__":
    main()
