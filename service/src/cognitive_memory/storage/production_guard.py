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


def identity_from_handle(handle: int, *, size: int | None = None) -> dict:
    """Identity of an already open Win32 handle. The handle is not closed."""
    info = BY_HANDLE_FILE_INFORMATION()
    ok = ctypes.windll.kernel32.GetFileInformationByHandle(handle, ctypes.byref(info))
    if not ok:
        raise OSError("file identity failed")
    return {
        "volume_serial": f"{info.dwVolumeSerialNumber:08X}",
        "file_index": (int(info.nFileIndexHigh) << 32) | int(info.nFileIndexLow),
        "size": int(info.nFileSizeHigh) << 32 | int(info.nFileSizeLow) if size is None else int(size),
        "links": int(info.nNumberOfLinks),
        "attributes": int(info.dwFileAttributes),
    }


def file_identity(path: Path) -> dict:
    """Read volume serial and file index. Opens a read handle only."""
    handle = ctypes.windll.kernel32.CreateFileW(
        str(path), 0x80000000, 0x7, None, 3, 0x80, None,
    )
    invalid = ctypes.c_void_p(-1).value
    if handle == invalid or handle == -1:
        raise OSError("cannot open " + str(path))
    try:
        return identity_from_handle(handle)
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def volume_free_bytes(path: Path) -> int:
    free = ctypes.c_ulonglong()
    kernel = ctypes.windll.kernel32
    kernel.GetDiskFreeSpaceExW.argtypes = [
        wintypes.LPCWSTR,
        ctypes.POINTER(ctypes.c_ulonglong),
        ctypes.POINTER(ctypes.c_ulonglong),
        ctypes.POINTER(ctypes.c_ulonglong),
    ]
    kernel.GetDiskFreeSpaceExW.restype = wintypes.BOOL
    ok = kernel.GetDiskFreeSpaceExW(str(Path(path).parent), ctypes.byref(free), None, None)
    if not ok:
        raise OSError("free space failed " + str(path))
    return int(free.value)


def required_free_bytes(*, database_bytes: int, backup_bytes: int) -> int:
    """Backup plus the database plus another full copy for WAL, temp, and recovery.

    The historical 7 MB index growth is not the minimum.
    """
    database_bytes = int(database_bytes)
    backup_bytes = int(backup_bytes)
    return backup_bytes + database_bytes + database_bytes


def space_budget(
    *,
    database_bytes: int,
    backup_bytes: int,
    restore_bytes: int,
    database_volume: str,
    backup_volume: str,
    restore_volume: str,
) -> dict:
    """Bytes that must still be free on each volume before 037 can start.

    The restore proof needs its own copy. That copy is charged to the volume
    that will hold it, not hidden inside the historical database-volume total.
    """
    charges: dict[str, int] = {}

    def add(volume: str, amount: int) -> None:
        charges[volume] = charges.get(volume, 0) + int(amount)

    add(database_volume, int(database_bytes) + int(database_bytes))
    if backup_volume == database_volume:
        add(database_volume, int(backup_bytes))
    add(restore_volume, int(restore_bytes))
    return charges


def volume_serial(path: Path) -> str:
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
    if (
        "034_tms_home_bank_grant_revision" in applied
        and "033_scenario_membership_object_index" in applied
        and "035_cross_bank_dependency" in applied
        and "038_cbcc_relationships_and_journal" not in applied
    ):
        raise ProductionMigrationForbidden("schema_038_not_in_full_migrator")
