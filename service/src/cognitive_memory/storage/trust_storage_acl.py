# -*- coding: utf-8 -*-
"""Trust-store DACL policy. Display names are not consulted.

The older name check in registry_durability stays unchanged so the M2-A.7.15
regression still shows that it misses unknown write ACEs. This module is the
admission policy. It does not touch the production trust directory.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

_FILE_WRITE_DATA = 0x00000002
_FILE_APPEND_DATA = 0x00000004
_FILE_WRITE_EA = 0x00000010
_FILE_EXECUTE = 0x00000020
_FILE_DELETE_CHILD = 0x00000040
_FILE_READ_ATTRIBUTES = 0x00000080
_FILE_WRITE_ATTRIBUTES = 0x00000100
_DELETE = 0x00010000
_READ_CONTROL = 0x00020000
_WRITE_DAC = 0x00040000
_WRITE_OWNER = 0x00080000
_SYNCHRONIZE = 0x00100000
_GENERIC_ALL = 0x10000000
_GENERIC_WRITE = 0x40000000
_FILE_READ_DATA = 0x00000001
_FILE_READ_EA = 0x00000008

_UNAPPROVED = _WRITE_DAC | _WRITE_OWNER | _GENERIC_ALL | _GENERIC_WRITE
_FOREIGN_WRITE = (
    _FILE_WRITE_DATA | _FILE_APPEND_DATA | _FILE_WRITE_EA | _FILE_DELETE_CHILD
    | _FILE_WRITE_ATTRIBUTES | _DELETE | _UNAPPROVED
)
_ALLOWLIST_MASK = (
    _READ_CONTROL | _SYNCHRONIZE | _FILE_READ_DATA | _FILE_WRITE_DATA | _FILE_APPEND_DATA
    | _FILE_READ_EA | _FILE_WRITE_EA | _FILE_EXECUTE | _FILE_DELETE_CHILD
    | _FILE_READ_ATTRIBUTES | _FILE_WRITE_ATTRIBUTES | _DELETE
)
_INHERITED_ACE = 0x10
_OBJECT_INHERIT = 0x01
_CONTAINER_INHERIT = 0x02
_ACCESS_ALLOWED = 0
_SE_FILE_OBJECT = 1
_OWNER_INFO = 0x1
_DACL_INFO = 0x4
_PROTECTED_DACL = 0x80000000
_TOKEN_QUERY = 0x0008
_TOKEN_USER = 1

_advapi = ctypes.WinDLL("advapi32", use_last_error=True)
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)


def _bind() -> None:
    _advapi.GetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _advapi.GetNamedSecurityInfoW.restype = wintypes.DWORD
    _advapi.SetNamedSecurityInfoW.argtypes = [
        wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD,
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    ]
    _advapi.SetNamedSecurityInfoW.restype = wintypes.DWORD
    _advapi.GetAclInformation.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
    _advapi.GetAclInformation.restype = wintypes.BOOL
    _advapi.GetAce.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
    _advapi.GetAce.restype = wintypes.BOOL
    _advapi.InitializeAcl.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
    _advapi.InitializeAcl.restype = wintypes.BOOL
    _advapi.AddAccessAllowedAceEx.argtypes = [ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    _advapi.AddAccessAllowedAceEx.restype = wintypes.BOOL
    _advapi.ConvertSidToStringSidW.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    _advapi.ConvertSidToStringSidW.restype = wintypes.BOOL
    _advapi.ConvertStringSidToSidW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)]
    _advapi.ConvertStringSidToSidW.restype = wintypes.BOOL
    _advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    _advapi.OpenProcessToken.restype = wintypes.BOOL
    _advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    _advapi.GetTokenInformation.restype = wintypes.BOOL
    _kernel.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel.LocalFree.restype = ctypes.c_void_p
    _kernel.GetCurrentProcess.restype = wintypes.HANDLE
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.CloseHandle.restype = wintypes.BOOL


_bind()


class _AclSize(ctypes.Structure):
    _fields_ = [("AceCount", wintypes.DWORD), ("AclBytesInUse", wintypes.DWORD), ("AclBytesFree", wintypes.DWORD)]


class _SidAndAttributes(ctypes.Structure):
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wintypes.DWORD)]


class _TokenUser(ctypes.Structure):
    _fields_ = [("User", _SidAndAttributes)]


def _sid_text(sid: ctypes.c_void_p) -> str:
    text = ctypes.c_wchar_p()
    if not _advapi.ConvertSidToStringSidW(sid, ctypes.byref(text)):
        raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
    try:
        return str(text.value)
    finally:
        _kernel.LocalFree(text)


def _sid_pointer(text: str) -> ctypes.c_void_p:
    sid = ctypes.c_void_p()
    if not _advapi.ConvertStringSidToSidW(text, ctypes.byref(sid)):
        raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    return sid


def lookup_account_sid(account: str) -> str:
    sid_size = wintypes.DWORD(0)
    domain_size = wintypes.DWORD(0)
    use = wintypes.DWORD(0)
    _advapi.LookupAccountNameW.argtypes = [
        wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
        wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD),
    ]
    _advapi.LookupAccountNameW.restype = wintypes.BOOL
    _advapi.LookupAccountNameW(None, account, None, ctypes.byref(sid_size), None, ctypes.byref(domain_size), ctypes.byref(use))
    sid = ctypes.create_string_buffer(sid_size.value)
    domain = ctypes.create_unicode_buffer(domain_size.value)
    if not _advapi.LookupAccountNameW(None, account, sid, ctypes.byref(sid_size), domain, ctypes.byref(domain_size), ctypes.byref(use)):
        raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
    return _sid_text(ctypes.cast(sid, ctypes.c_void_p))


def current_user_sid() -> str:
    token = wintypes.HANDLE()
    if not _advapi.OpenProcessToken(_kernel.GetCurrentProcess(), _TOKEN_QUERY, ctypes.byref(token)):
        raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
    try:
        size = wintypes.DWORD(0)
        _advapi.GetTokenInformation(token, _TOKEN_USER, None, 0, ctypes.byref(size))
        buffer = ctypes.create_string_buffer(size.value)
        if not _advapi.GetTokenInformation(token, _TOKEN_USER, buffer, size, ctypes.byref(size)):
            raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
        user = ctypes.cast(buffer, ctypes.POINTER(_TokenUser)).contents
        return _sid_text(user.User.Sid)
    finally:
        _kernel.CloseHandle(token)


def read_security(path: Path) -> dict:
    """Read owner and DACL ACEs by SID. Fail closed when the call fails."""
    owner = ctypes.c_void_p()
    group = ctypes.c_void_p()
    dacl = ctypes.c_void_p()
    sacl = ctypes.c_void_p()
    descriptor = ctypes.c_void_p()
    name = ctypes.create_unicode_buffer(str(path))
    status = _advapi.GetNamedSecurityInfoW(
        name, _SE_FILE_OBJECT, _OWNER_INFO | _DACL_INFO,
        ctypes.byref(owner), ctypes.byref(group), ctypes.byref(dacl), ctypes.byref(sacl), ctypes.byref(descriptor),
    )
    if status != 0:
        raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
    try:
        aces = []
        if dacl.value:
            size = _AclSize()
            if not _advapi.GetAclInformation(dacl, ctypes.byref(size), ctypes.sizeof(size), 2):
                raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
            for index in range(size.AceCount):
                ace = ctypes.c_void_p()
                if not _advapi.GetAce(dacl, index, ctypes.byref(ace)):
                    raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
                header = ctypes.cast(ace, ctypes.POINTER(ctypes.c_ubyte * 4)).contents
                ace_type = header[0]
                flags = header[1]
                mask = ctypes.cast(ace.value + 4, ctypes.POINTER(wintypes.DWORD)).contents.value
                aces.append({
                    "type": int(ace_type),
                    "flags": int(flags),
                    "mask": int(mask),
                    "sid": _sid_text(ace.value + 8),
                    "inherited": bool(flags & _INHERITED_ACE),
                })
        else:
            aces.append({"type": _ACCESS_ALLOWED, "flags": 0, "mask": _GENERIC_ALL, "sid": "S-1-1-0", "inherited": False, "null_dacl": True})
        return {"owner": _sid_text(owner), "aces": aces}
    finally:
        _kernel.LocalFree(descriptor)


def _set_protected_dacl(path: Path, allow_sids: tuple[str, ...], *, directory: bool) -> None:
    if not allow_sids:
        raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    buffer = ctypes.create_string_buffer(4096)
    if not _advapi.InitializeAcl(buffer, len(buffer), 2):
        raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    flags = (_OBJECT_INHERIT | _CONTAINER_INHERIT) if directory else 0
    sid_pointers = []
    try:
        for text in allow_sids:
            sid = _sid_pointer(text)
            sid_pointers.append(sid)
            if not _advapi.AddAccessAllowedAceEx(buffer, 2, flags, _ALLOWLIST_MASK, sid):
                raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
        name = ctypes.create_unicode_buffer(str(path))
        status = _advapi.SetNamedSecurityInfoW(
            name, _SE_FILE_OBJECT, _DACL_INFO | _PROTECTED_DACL,
            None, None, ctypes.cast(buffer, ctypes.c_void_p), None,
        )
        if status != 0:
            raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    finally:
        for sid in sid_pointers:
            _kernel.LocalFree(sid)


def grant_sid(path: Path, sid_text: str, mask: int) -> None:
    """Test helper. Add one allow ACE without removing the existing DACL."""
    current = read_security(path)
    buffer = ctypes.create_string_buffer(8192)
    if not _advapi.InitializeAcl(buffer, len(buffer), 2):
        raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    pointers = []
    try:
        for ace in current["aces"]:
            if ace.get("null_dacl"):
                continue
            sid = _sid_pointer(ace["sid"])
            pointers.append(sid)
            if not _advapi.AddAccessAllowedAceEx(buffer, 2, ace["flags"] & ~_INHERITED_ACE, ace["mask"], sid):
                raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
        extra = _sid_pointer(sid_text)
        pointers.append(extra)
        if not _advapi.AddAccessAllowedAceEx(buffer, 2, 0, mask, extra):
            raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
        name = ctypes.create_unicode_buffer(str(path))
        status = _advapi.SetNamedSecurityInfoW(
            name, _SE_FILE_OBJECT, _DACL_INFO | _PROTECTED_DACL,
            None, None, ctypes.cast(buffer, ctypes.c_void_p), None,
        )
        if status != 0:
            raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    finally:
        for sid in pointers:
            _kernel.LocalFree(sid)


def offending_ace(ace: dict, allow_sids: set[str]) -> str | None:
    if ace["type"] != _ACCESS_ALLOWED:
        if ace["type"] != 1:
            return "unrecognized_ace"
        return None
    mask = int(ace["mask"])
    sid = ace["sid"]
    if mask & _UNAPPROVED:
        return "unapproved_control:" + sid
    if sid not in allow_sids and mask & _FOREIGN_WRITE:
        return "foreign_write:" + sid
    return None


_ADMINISTRATORS = "S-1-5-32-544"


def assert_trust_acl(path: Path, allow_sids: set[str]) -> dict:
    security = read_security(path)
    for ace in security["aces"]:
        if offending_ace(ace, allow_sids):
            raise IsolatedMigrationError("trust_acl_rejected", committed=False)
    # This token creates objects owned by Administrators, and Windows refused
    # a change to the user SID. That owner is recorded, not treated as a write grant.
    if security["owner"] not in set(allow_sids) | {_ADMINISTRATORS}:
        raise IsolatedMigrationError("trust_acl_owner_rejected", committed=False)
    return security


def _set_owner(path: Path, sid_text: str) -> None:
    sid = _sid_pointer(sid_text)
    try:
        name = ctypes.create_unicode_buffer(str(path))
        status = _advapi.SetNamedSecurityInfoW(name, _SE_FILE_OBJECT, _OWNER_INFO, sid, None, None, None)
        if status != 0:
            raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    finally:
        _kernel.LocalFree(sid)


def assert_tree(root: Path, allow_sids: set[str]) -> None:
    if not root.exists():
        raise IsolatedMigrationError("trust_acl_unreadable", committed=False)
    assert_trust_acl(root, allow_sids)
    for child in root.rglob("*"):
        assert_trust_acl(child, allow_sids)


def review_parent(path: Path, allow_sids: set[str]) -> dict:
    parent = path.parent
    try:
        assert_trust_acl(parent, allow_sids)
    except IsolatedMigrationError as exc:
        return {"parent": str(parent), "protected": False, "reason": str(exc)}
    return {"parent": str(parent), "protected": True, "reason": "allowlist"}


def lock_path(path: Path, allow_sids: tuple[str, ...]) -> None:
    try:
        _set_owner(path, allow_sids[0])
    except IsolatedMigrationError:
        owner = read_security(path)["owner"]
        if owner not in set(allow_sids) | {_ADMINISTRATORS}:
            raise
    _set_protected_dacl(path, allow_sids, directory=path.is_dir())
    assert_trust_acl(path, set(allow_sids))


def create_controlled_root(root: Path) -> tuple[str, ...]:
    """Create a directory whose DACL does not inherit the caller's parent."""
    root.mkdir(parents=True, exist_ok=False)
    allow = (current_user_sid(),)
    lock_path(root, allow)
    return allow


def prepare_trust_tree(root: Path) -> tuple[str, ...]:
    allow = create_controlled_root(root)
    for name in ("trust", "backup", "restore"):
        (root / name).mkdir()
    lock_tree(root, allow)
    return allow


def lock_tree(root: Path, allow_sids: tuple[str, ...]) -> None:
    if not root.is_dir():
        raise IsolatedMigrationError("trust_acl_apply_failed", committed=False)
    lock_path(root, allow_sids)
    for child in sorted(root.rglob("*"), key=lambda item: (item.is_file(), str(item))):
        lock_path(child, allow_sids)
    assert_tree(root, set(allow_sids))
