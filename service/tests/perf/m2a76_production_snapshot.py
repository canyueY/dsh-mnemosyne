# -*- coding: utf-8 -*-
"""Read-only production inventory and a new SQLite backup. Does not migrate."""
from __future__ import annotations

import ctypes
import hashlib
import json
import sqlite3
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path

SOURCE = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db")
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
DEST_ROOT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M2A76\production-backup") / STAMP


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class BY_HANDLE_FILE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("dwFileAttributes", wintypes.DWORD),
        ("ftCreationTime", FILETIME),
        ("ftLastAccessTime", FILETIME),
        ("ftLastWriteTime", FILETIME),
        ("dwVolumeSerialNumber", wintypes.DWORD),
        ("nFileSizeHigh", wintypes.DWORD),
        ("nFileSizeLow", wintypes.DWORD),
        ("nNumberOfLinks", wintypes.DWORD),
        ("nFileIndexHigh", wintypes.DWORD),
        ("nFileIndexLow", wintypes.DWORD),
    ]


def _identity(path: Path) -> dict:
    handle = ctypes.windll.kernel32.CreateFileW(
        str(path), 0x80000000, 0x7, None, 3, 0x80, None,
    )
    if handle == ctypes.c_void_p(-1).value or handle == -1:
        raise SystemExit("cannot open " + str(path))
    info = BY_HANDLE_FILE_INFORMATION()
    ok = ctypes.windll.kernel32.GetFileInformationByHandle(handle, ctypes.byref(info))
    ctypes.windll.kernel32.CloseHandle(handle)
    if not ok:
        raise SystemExit("file identity failed " + str(path))
    return {
        "volume_serial": f"{info.dwVolumeSerialNumber:08X}",
        "file_index": (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow),
        "links": int(info.nNumberOfLinks),
        "attributes": int(info.dwFileAttributes),
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stat(path: Path) -> dict:
    item = path.stat()
    return {
        "path": str(path),
        "exists": path.exists(),
        "bytes": item.st_size if path.exists() else None,
        "mtime": datetime.fromtimestamp(item.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if path.exists() else None,
        "identity": _identity(path) if path.exists() and path.is_file() else None,
    }


def _ro(path: Path) -> sqlite3.Connection:
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _summary(path: Path) -> dict:
    conn = _ro(path)
    migrations = [str(row[0]) for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
    indexes = [
        {"name": str(row[0]), "table": str(row[1]), "sql": str(row[2] or "")}
        for row in conn.execute(
            "SELECT name, tbl_name, sql FROM sqlite_master WHERE type='index' ORDER BY name"
        )
    ]
    tables = {
        name: int(conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0])
        for name in (
            "events", "outbox", "inbox", "tms_beliefs", "tms_justifications",
            "claims", "evidences", "memory_banks", "idempotency_keys",
        )
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
    }
    event_sql = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='events'"
    ).fetchone()
    event_indexes = [item for item in indexes if item["table"] == "events"]
    version = str(conn.execute("SELECT sqlite_version()").fetchone()[0])
    sync = int(conn.execute("PRAGMA synchronous").fetchone()[0])
    journal = str(conn.execute("PRAGMA journal_mode").fetchone()[0])
    conn.close()
    return {
        "sqlite_version": version,
        "synchronous": sync,
        "journal_mode": journal,
        "migrations": migrations,
        "has_037": "037_events_recorded_index" in migrations,
        "events_sql": None if event_sql is None else str(event_sql[0]),
        "event_indexes": event_indexes,
        "has_idx_events_recorded": any(item["name"] == "idx_events_recorded" for item in event_indexes),
        "tables": tables,
    }


def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit("production database missing")
    if "production-backup" in str(DEST_ROOT).lower() and "mnemosyne-m2a76" not in str(DEST_ROOT).lower():
        raise SystemExit("backup path is ambiguous")
    if DEST_ROOT.exists():
        raise SystemExit("backup directory already exists")
    before = {name: _stat(SOURCE.parent / name) for name in ("memory.db", "memory.db-wal", "memory.db-shm")}
    before["memory.db"]["sha256"] = _sha256(SOURCE)
    if (SOURCE.parent / "memory.db-wal").exists():
        before["memory.db-wal"]["sha256"] = _sha256(SOURCE.parent / "memory.db-wal")
    live = _summary(SOURCE)
    DEST_ROOT.mkdir(parents=True)
    backup = DEST_ROOT / "memory.backup.db"
    src = _ro(SOURCE)
    dst = sqlite3.connect(backup)
    with dst:
        src.backup(dst)
    dst.close()
    src.close()
    after = {name: _stat(SOURCE.parent / name) for name in ("memory.db", "memory.db-wal", "memory.db-shm")}
    if before["memory.db"]["bytes"] != after["memory.db"]["bytes"] or before["memory.db"]["identity"] != after["memory.db"]["identity"]:
        raise SystemExit("production database identity changed during backup")
    check = sqlite3.connect(backup)
    integrity = str(check.execute("PRAGMA integrity_check").fetchone()[0])
    quick = str(check.execute("PRAGMA quick_check").fetchone()[0])
    check.close()
    if integrity != "ok" or quick != "ok":
        raise SystemExit(f"backup check failed {integrity} {quick}")
    restored = DEST_ROOT / "restored" / "memory.db"
    restored.parent.mkdir()
    src_backup = sqlite3.connect(backup)
    dst_restored = sqlite3.connect(restored)
    with dst_restored:
        src_backup.backup(dst_restored)
    dst_restored.close()
    src_backup.close()
    report = {
        "stamp": STAMP,
        "source": before,
        "source_after": after,
        "live_summary": live,
        "backup": {
            "path": str(backup),
            "sha256": _sha256(backup),
            "bytes": backup.stat().st_size,
            "integrity_check": integrity,
            "quick_check": quick,
        },
        "restored_summary": _summary(restored),
    }
    (DEST_ROOT / "inventory.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "stamp": STAMP,
        "backup": str(backup),
        "events": live["tables"].get("events"),
        "migrations": len(live["migrations"]),
        "has_037": live["has_037"],
        "has_index": live["has_idx_events_recorded"],
        "integrity": integrity,
        "bytes": before["memory.db"]["bytes"],
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
