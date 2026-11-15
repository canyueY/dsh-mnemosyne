# -*- coding: utf-8 -*-
"""Refuse schema writes against the live production database file."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

# Identity recorded by the M2-A.7.6 read-only inventory on 2026-11-15.
# A matching file index is the same file, including a hard link.
LIVE_PATH = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db")
LIVE_VOLUME_SERIAL = "C6835636"
LIVE_FILE_INDEX = 3096224744833944
LIVE_SIZE = 963579904


class ProductionMigrationForbidden(RuntimeError):
    """The live production database must not be migrated by this branch."""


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


def file_identity(path: Path) -> dict:
    """Read volume serial and file index. Opens a read handle only."""
    handle = ctypes.windll.kernel32.CreateFileW(
        str(path), 0x80000000, 0x7, None, 3, 0x80, None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle == invalid or handle == -1:
        raise OSError("cannot open " + str(path))
    info = BY_HANDLE_FILE_INFORMATION()
    try:
        ok = ctypes.windll.kernel32.GetFileInformationByHandle(handle, ctypes.byref(info))
        if not ok:
            raise OSError("file identity failed " + str(path))
        return {
            "volume_serial": f"{info.dwVolumeSerialNumber:08X}",
            "file_index": (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow),
            "size": int(path.stat().st_size),
            "links": int(info.nNumberOfLinks),
            "attributes": int(info.dwFileAttributes),
        }
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def is_live_production(path: Path) -> bool:
    candidate = Path(path)
    try:
        if candidate.resolve() == LIVE_PATH.resolve():
            return True
    except OSError:
        if candidate == LIVE_PATH:
            return True
    if not candidate.is_file():
        return False
    try:
        ident = file_identity(candidate)
    except OSError:
        return False
    return (
        ident["volume_serial"] == LIVE_VOLUME_SERIAL
        and ident["file_index"] == LIVE_FILE_INDEX
        and ident["size"] == LIVE_SIZE
    )


def is_reparse_point(path: Path) -> bool:
    """True when the leaf path is a symlink, junction, or other reparse point."""
    attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
    if attrs == 0xFFFFFFFF:
        return False
    return bool(int(attrs) & 0x400)


def sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def refuse_live_production(path: Path) -> None:
    if is_live_production(path):
        raise ProductionMigrationForbidden("live_production_database")


def refuse_production_shaped(conn) -> None:
    """A database already at the production 034 shape cannot take the full migrator."""
    existing = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if not existing:
        return
    applied = {row[0] for row in conn.execute("SELECT id FROM schema_migrations")}
    if (
        "034_tms_home_bank_grant_revision" in applied
        and "033_scenario_membership_object_index" in applied
        and "035_cross_bank_dependency" not in applied
        and "036_execution_context_and_cursor" not in applied
    ):
        raise ProductionMigrationForbidden("production_shaped_database")
