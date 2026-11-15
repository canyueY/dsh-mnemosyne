# -*- coding: utf-8 -*-
"""Windows credential custody for 037 signing keys.

The executor never imports this module. A user-level credential is not a
hardware boundary: anyone who can run as this Windows user can read it.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from cognitive_memory.storage.admitted_037 import PRODUCTION_PURPOSE
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def _advapi32():
    library = ctypes.WinDLL("advapi32", use_last_error=True)
    library.CredWriteW.argtypes = [ctypes.POINTER(_CREDENTIAL), wintypes.DWORD]
    library.CredWriteW.restype = wintypes.BOOL
    library.CredReadW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_CREDENTIAL)),
    ]
    library.CredReadW.restype = wintypes.BOOL
    library.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    library.CredDeleteW.restype = wintypes.BOOL
    library.CredFree.argtypes = [ctypes.c_void_p]
    return library


def credential_target(purpose: str, anchor_id: str, revision: int) -> str:
    if purpose == PRODUCTION_PURPOSE:
        raise IsolatedMigrationError("production_key_not_created", committed=False)
    if not anchor_id or "/" in anchor_id or "\\" in anchor_id:
        raise IsolatedMigrationError("anchor_id_invalid", committed=False)
    return f"Mnemosyne037/{purpose}/{anchor_id}/r{int(revision)}"


def store_seed(purpose: str, anchor_id: str, revision: int, seed: bytes) -> None:
    """Store a 32-byte seed. The seed is not returned and must not be logged."""
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        raise IsolatedMigrationError("signing_seed_invalid", committed=False)
    target = credential_target(purpose, anchor_id, revision)
    blob = ctypes.create_string_buffer(bytes(seed), 32)
    credential = _CREDENTIAL()
    credential.Type = _CRED_TYPE_GENERIC
    credential.TargetName = target
    credential.CredentialBlobSize = 32
    credential.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_char))
    credential.Persist = _CRED_PERSIST_LOCAL_MACHINE
    credential.UserName = "mnemosyne-037-signer"
    credential.Comment = "037 signing seed"
    if not _advapi32().CredWriteW(ctypes.byref(credential), 0):
        raise OSError("credential write failed " + str(ctypes.get_last_error()))


def load_seed(purpose: str, anchor_id: str, revision: int) -> bytes:
    target = credential_target(purpose, anchor_id, revision)
    pointer = ctypes.POINTER(_CREDENTIAL)()
    library = _advapi32()
    if not library.CredReadW(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
        raise IsolatedMigrationError("signing_seed_missing", committed=False)
    try:
        record = pointer.contents
        size = int(record.CredentialBlobSize)
        if size != 32 or not record.CredentialBlob:
            raise IsolatedMigrationError("signing_seed_invalid", committed=False)
        return ctypes.string_at(record.CredentialBlob, size)
    finally:
        library.CredFree(pointer)


def delete_seed(purpose: str, anchor_id: str, revision: int) -> None:
    target = credential_target(purpose, anchor_id, revision)
    _advapi32().CredDeleteW(target, _CRED_TYPE_GENERIC, 0)
