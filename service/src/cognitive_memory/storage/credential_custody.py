# -*- coding: utf-8 -*-
"""Windows credential custody for 037 signing keys.

The executor never imports this module. A user-level credential is not a
hardware boundary: anyone who can run as this Windows user can read it.
"""
from __future__ import annotations

import ctypes
import json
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


def _meta_target(purpose: str, anchor_id: str, revision: int) -> str:
    return credential_target(purpose, anchor_id, revision) + "/meta"


def _write_blob(target: str, blob: bytes, comment: str) -> None:
    buffer = ctypes.create_string_buffer(bytes(blob), len(blob))
    credential = _CREDENTIAL()
    credential.Type = _CRED_TYPE_GENERIC
    credential.TargetName = target
    credential.CredentialBlobSize = len(blob)
    credential.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))
    credential.Persist = _CRED_PERSIST_LOCAL_MACHINE
    credential.UserName = "mnemosyne-037-signer"
    credential.Comment = comment
    if not _advapi32().CredWriteW(ctypes.byref(credential), 0):
        raise IsolatedMigrationError("credential_store_unavailable", committed=False)


def _credential_error() -> int:
    return int(ctypes.get_last_error())


def _read_blob(target: str) -> bytes | None:
    pointer = ctypes.POINTER(_CREDENTIAL)()
    library = _advapi32()
    if not library.CredReadW(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
        error = _credential_error()
        if error == 1168:
            return None
        raise IsolatedMigrationError("credential_store_unavailable", committed=False)
    try:
        record = pointer.contents
        if not record.CredentialBlob:
            return b""
        return ctypes.string_at(record.CredentialBlob, int(record.CredentialBlobSize))
    finally:
        library.CredFree(pointer)


def write_custody(purpose: str, anchor_id: str, revision: int, *, role: str, created_at: str, lifecycle: str = "ACTIVE") -> dict:
    """Record custody metadata. This blob never contains the signing seed."""
    if lifecycle not in {"ACTIVE", "SUSPENDED", "EXPIRED", "REVOKED"}:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    reference = credential_target(purpose, anchor_id, revision)
    current = read_custody(purpose, anchor_id, revision)
    if current and current["lifecycle"] == "REVOKED" and lifecycle != "REVOKED":
        raise IsolatedMigrationError("revoked_credential_not_restored", committed=False)
    meta = {
        "anchor_id": anchor_id,
        "purpose": purpose,
        "role": role,
        "revision": int(revision),
        "credential_reference": reference,
        "created_at": created_at,
        "lifecycle": lifecycle,
    }
    _write_blob(_meta_target(purpose, anchor_id, revision), json.dumps(meta, sort_keys=True).encode("utf-8"), "037 custody metadata")
    return meta


def read_custody(purpose: str, anchor_id: str, revision: int) -> dict | None:
    raw = _read_blob(_meta_target(purpose, anchor_id, revision))
    if raw is None:
        return None
    try:
        meta = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise IsolatedMigrationError("credential_store_unavailable", committed=False) from exc
    if int(meta.get("revision", -1)) != int(revision):
        raise IsolatedMigrationError("credential_revision_mismatch", committed=False)
    return meta


def load_seed(purpose: str, anchor_id: str, revision: int) -> bytes:
    meta = read_custody(purpose, anchor_id, revision)
    if meta is not None:
        if meta["lifecycle"] == "REVOKED":
            raise IsolatedMigrationError("credential_revoked", committed=False)
        if meta["lifecycle"] == "SUSPENDED":
            raise IsolatedMigrationError("credential_suspended", committed=False)
        if meta["lifecycle"] != "ACTIVE":
            raise IsolatedMigrationError("credential_expired", committed=False)
    target = credential_target(purpose, anchor_id, revision)
    pointer = ctypes.POINTER(_CREDENTIAL)()
    library = _advapi32()
    if not library.CredReadW(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
        error = _credential_error()
        if error == 1168:
            raise IsolatedMigrationError("signing_seed_missing", committed=False)
        raise IsolatedMigrationError("credential_store_unavailable", committed=False)
    try:
        record = pointer.contents
        size = int(record.CredentialBlobSize)
        if size != 32 or not record.CredentialBlob:
            raise IsolatedMigrationError("signing_seed_invalid", committed=False)
        return ctypes.string_at(record.CredentialBlob, size)
    finally:
        library.CredFree(pointer)


def delete_seed(purpose: str, anchor_id: str, revision: int) -> None:
    library = _advapi32()
    library.CredDeleteW(credential_target(purpose, anchor_id, revision), _CRED_TYPE_GENERIC, 0)
    library.CredDeleteW(_meta_target(purpose, anchor_id, revision), _CRED_TYPE_GENERIC, 0)


def verify_custody(purpose: str, anchor_id: str, revision: int) -> dict:
    """Return custody metadata only. The signing seed is not included."""
    meta = read_custody(purpose, anchor_id, revision)
    if meta is None:
        raise IsolatedMigrationError("signing_seed_missing", committed=False)
    seed = load_seed(purpose, anchor_id, revision)
    if len(seed) != 32:
        raise IsolatedMigrationError("signing_seed_invalid", committed=False)
    del seed
    return {key: meta[key] for key in ("anchor_id", "purpose", "role", "revision", "credential_reference", "created_at", "lifecycle")}
