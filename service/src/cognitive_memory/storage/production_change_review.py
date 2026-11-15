# -*- coding: utf-8 -*-
"""Preflight for a 037 production change request.

This module does not consume a permit and does not open live production mode.
The frozen executor remains the only migration writer. A failed backup or
space check must stop the caller before PermitLedger.approve.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_guard import (
    ProductionMigrationForbidden,
    is_live_production,
    refuse_live_production,
    sha256_file,
    volume_free_bytes,
)

# The only production-execution switch. Environment variables are not read
# to decide it. This phase leaves it false.
PRODUCTION_EXECUTION_APPROVED = False
LIVE_PRODUCTION_MODE = "closed"

KEY_TABLES = (
    "events",
    "outbox",
    "inbox",
    "tms_beliefs",
    "tms_justifications",
    "claims",
    "evidences",
    "memory_banks",
    "idempotency_keys",
    "agent_grants",
)


def assert_live_execution_closed() -> None:
    """Fail closed. Names in the environment do not change the result."""
    _ignored = (
        os.environ.get("MNEMOSYNE_PRODUCTION_MODE"),
        os.environ.get("MNEMOSYNE_ALLOW_LIVE"),
        os.environ.get("MNEMOSYNE_037_EXECUTE"),
    )
    if _ignored and LIVE_PRODUCTION_MODE == "closed" and not PRODUCTION_EXECUTION_APPROVED:
        raise ProductionMigrationForbidden("live_production_mode_closed")
    raise ProductionMigrationForbidden("live_production_mode_closed")


def evaluate_space(
    *,
    same_volume: bool,
    database_bytes: int,
    backup_bytes: int,
    database_free: int,
    backup_free: int,
) -> dict:
    """Separate the backup volume from the database volume when they differ.

    On one volume the historical rule remains backup + database + database.
    """
    database_bytes = int(database_bytes)
    backup_bytes = int(backup_bytes)
    if same_volume:
        required_database = backup_bytes + database_bytes + database_bytes
        required_backup = required_database
        accepted = int(database_free) >= required_database
    else:
        required_database = database_bytes + database_bytes
        required_backup = backup_bytes
        accepted = int(database_free) >= required_database and int(backup_free) >= required_backup
    return {
        "same_volume": bool(same_volume),
        "required_database_volume": required_database,
        "required_backup_volume": required_backup,
        "database_free": int(database_free),
        "backup_free": int(backup_free),
        "accepted": accepted,
        "reason": "ok" if accepted else "insufficient_space",
    }


def measure_space(database_path: Path, backup_directory: Path, *, database_bytes: int, backup_bytes: int) -> dict:
    database_path = Path(database_path)
    backup_directory = Path(backup_directory)
    same = _volume_serial(database_path) == _volume_serial(backup_directory)
    measured = evaluate_space(
        same_volume=same,
        database_bytes=database_bytes,
        backup_bytes=backup_bytes,
        database_free=volume_free_bytes(database_path),
        backup_free=volume_free_bytes(backup_directory / "space-probe"),
    )
    if not measured["accepted"]:
        raise IsolatedMigrationError("insufficient_space", committed=False, durable=measured)
    return measured


def create_verified_backup(source: Path, destination: Path) -> dict:
    """Copy through SQLite's backup API. The destination is never the live file."""
    source = Path(source)
    destination = Path(destination)
    refuse_live_production(destination)
    if is_live_production(source):
        _read_only_backup(source, destination)
    else:
        _read_only_backup(source, destination)
    return backup_gate(source, destination)


def backup_gate(source: Path, backup: Path, *, expected_sha256: str | None = None) -> dict:
    """Validate a backup before any permit exists. This function has no ledger."""
    source = Path(source)
    backup = Path(backup)
    if not backup.is_file():
        raise IsolatedMigrationError("backup_missing", committed=False)
    digest = sha256_file(backup)
    if expected_sha256 is not None and digest != expected_sha256:
        raise IsolatedMigrationError(
            "backup_sha256_mismatch",
            committed=False,
            durable={"actual": digest},
        )
    opened = _open_checks(backup)
    source_counts = table_counts(source)
    backup_counts = table_counts(backup)
    if source_counts != backup_counts:
        raise IsolatedMigrationError(
            "backup_counts_mismatch",
            committed=False,
            durable={"source": source_counts, "backup": backup_counts},
        )
    return {"sha256": digest, "counts": backup_counts, **opened}


def restore_copy(backup: Path, restored: Path) -> dict:
    """Read the backup into a new file and compare it with the backup itself."""
    backup = Path(backup)
    restored = Path(restored)
    refuse_live_production(restored)
    try:
        _read_only_backup(backup, restored)
    except IsolatedMigrationError as exc:
        if str(exc) == "backup_target_unwritable":
            raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
        raise
    except OSError as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_restore_failed", committed=False) from exc
    restored_checks = _open_checks(restored)
    if table_counts(backup) != table_counts(restored):
        raise IsolatedMigrationError("backup_restore_failed", committed=False, durable={"reason": "counts"})
    return {"sha256": sha256_file(restored), "counts": table_counts(restored), **restored_checks}


def table_counts(path: Path) -> dict:
    conn = _connect_ro(path)
    try:
        present = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        counts = {}
        for name in KEY_TABLES:
            if name in present:
                counts[name] = int(conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])
        return counts
    finally:
        conn.close()


def _open_checks(path: Path) -> dict:
    try:
        conn = _connect_ro(path)
    except sqlite3.Error as exc:
        raise IsolatedMigrationError("backup_not_restorable", committed=False) from exc
    try:
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            quick = conn.execute("PRAGMA quick_check").fetchone()[0]
        except sqlite3.Error as exc:
            raise IsolatedMigrationError("backup_not_restorable", committed=False) from exc
    finally:
        conn.close()
    if integrity != "ok" or quick != "ok":
        raise IsolatedMigrationError(
            "backup_not_restorable",
            committed=False,
            durable={"integrity": integrity, "quick_check": quick},
        )
    return {"integrity": integrity, "quick_check": quick}


def _connect_ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def _read_only_backup(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    src = None
    dst = None
    try:
        src = _connect_ro(source)
        dst = sqlite3.connect(destination)
        src.backup(dst)
        dst.commit()
        dst.execute("PRAGMA synchronous=FULL")
        dst.execute("PRAGMA journal_mode=WAL").fetchone()
        dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except OSError as exc:
        raise IsolatedMigrationError("backup_target_unwritable", committed=False) from exc
    except sqlite3.Error as exc:
        message = str(exc).lower()
        if "disk is full" in message:
            raise IsolatedMigrationError("insufficient_space", committed=False) from exc
        if "unable to open" in message or "readonly" in message:
            raise IsolatedMigrationError("backup_target_unwritable", committed=False) from exc
        raise IsolatedMigrationError("backup_not_restorable", committed=False) from exc
    finally:
        if src is not None:
            src.close()
        if dst is not None:
            dst.close()


def _volume_serial(path: Path) -> str:
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    kernel.GetVolumePathNameW.restype = wintypes.BOOL
    kernel.GetVolumeInformationW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPWSTR,
        wintypes.DWORD,
    ]
    kernel.GetVolumeInformationW.restype = wintypes.BOOL
    target = path if path.exists() else path.parent
    root = ctypes.create_unicode_buffer(1024)
    if not kernel.GetVolumePathNameW(str(target), root, 1024):
        raise OSError("volume path failed")
    serial = wintypes.DWORD()
    if not kernel.GetVolumeInformationW(root.value, None, 0, ctypes.byref(serial), None, None, None, 0):
        raise OSError("volume information failed")
    return f"{int(serial.value):08X}"
