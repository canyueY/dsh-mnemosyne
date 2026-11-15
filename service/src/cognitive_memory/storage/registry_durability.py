# -*- coding: utf-8 -*-
"""Windows registry replace and recovery. This is not a POSIX directory fsync.

MoveFileExW with MOVEFILE_WRITE_THROUGH waits until the rename is on disk.
That is not proof the machine can survive power loss, and it is not directory fsync.
A privileged user who restores every sidecar can still roll the trust files back.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
from ctypes import wintypes
from pathlib import Path

_MOVEFILE_REPLACE_EXISTING = 0x1
_MOVEFILE_WRITE_THROUGH = 0x8
REPLACE_METHOD = "MoveFileExW|MOVEFILE_WRITE_THROUGH"
DIRECTORY_FSYNC = "not_equivalent"


def replace_flushed(temporary: Path, registry: Path) -> None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    kernel.MoveFileExW.restype = wintypes.BOOL
    flags = _MOVEFILE_REPLACE_EXISTING | _MOVEFILE_WRITE_THROUGH
    if not kernel.MoveFileExW(str(temporary), str(registry), flags):
        raise OSError(ctypes.get_last_error(), "MoveFileExW failed")


def _fsync(path: Path) -> None:
    with path.open("rb+") as handle:
        handle.flush()
        os.fsync(handle.fileno())


def previous_path(path: Path) -> Path:
    return Path(str(path) + ".previous")


def generation_path(path: Path) -> Path:
    return Path(str(path) + ".generation")


def keep_previous(registry: Path) -> None:
    """Copy the last sealed file. Do not copy a file that fails its own seal."""
    if not registry.is_file():
        return
    seal = Path(str(registry) + ".seal")
    raw = registry.read_bytes()
    if not seal.is_file() or seal.read_text(encoding="ascii").strip() != hashlib.sha256(raw).hexdigest():
        return
    destination = previous_path(registry)
    destination.write_bytes(raw)
    _fsync(destination)


def commit_generation(registry: Path, digest: str) -> None:
    path = generation_path(registry)
    current = 0
    if path.is_file():
        try:
            current = int(json.loads(path.read_text(encoding="utf-8"))["generation"])
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            current = 0
    payload = {"committed": True, "generation": current + 1, "sha256": digest}
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    _fsync(temporary)
    temporary.replace(path)


def assess(registry: Path) -> dict:
    """Report trust in the current file. This function does not rewrite anything."""
    from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
    if not registry.is_file():
        raise IsolatedMigrationError("RECONCILE_REQUIRED", committed=False)
    raw = registry.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    seal = Path(str(registry) + ".seal")
    generation_file = generation_path(registry)
    result = {
        "current_sha256": digest,
        "seal_matches": seal.is_file() and seal.read_text(encoding="ascii").strip() == digest,
        "generation": None,
        "generation_sha256": None,
        "previous_sha256": None,
        "status": "RECONCILE_REQUIRED",
    }
    previous = previous_path(registry)
    if previous.is_file():
        result["previous_sha256"] = hashlib.sha256(previous.read_bytes()).hexdigest()
    if not generation_file.is_file() or not result["seal_matches"]:
        return result
    try:
        recorded = json.loads(generation_file.read_text(encoding="utf-8"))
        result["generation"] = int(recorded["generation"])
        result["generation_sha256"] = str(recorded["sha256"])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return result
    if recorded.get("committed") is True and result["generation_sha256"] == digest:
        result["status"] = "trusted"
    return result


def backup_registry(registry: Path, destination: Path) -> dict:
    """Copy the public registry and its sidecars. No credential material is included."""
    from cognitive_memory.storage.trust_registry import load_registry
    state = assess(registry)
    if state["status"] != "trusted":
        from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
        raise IsolatedMigrationError("RECONCILE_REQUIRED", committed=False)
    destination.mkdir(parents=True, exist_ok=True)
    raw = registry.read_bytes()
    (destination / "registry.json").write_bytes(raw)
    for suffix in (".seal", ".generation", ".revocations.jsonl"):
        source = Path(str(registry) + suffix)
        if source.is_file():
            (destination / ("registry.json" + suffix)).write_bytes(source.read_bytes())
    loaded = load_registry(registry)
    metadata = {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "generation": state["generation"],
        "anchor_count": len(loaded["anchors"]),
        "fingerprints": [item["fingerprint"] for item in loaded["anchors"]],
        "lifecycles": [item["lifecycle"] for item in loaded["anchors"]],
        "revisions": [item["revision"] for item in loaded["anchors"]],
    }
    (destination / "metadata.json").write_text(json.dumps(metadata, sort_keys=True), encoding="utf-8")
    return metadata


def acl_text(path: Path) -> str:
    completed = subprocess.run(["icacls", str(path)], capture_output=True, text=True, check=False)
    return (completed.stdout or "") + (completed.stderr or "")


def assert_registry_acl(path: Path) -> None:
    """Reject a registry that grants write to broad principals. This does not protect the private key."""
    from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
    text = acl_text(path)
    loose_markers = ("Everyone:", "所有人:", "BUILTIN\\Users:", "BUILTIN\\使用者:", "NT AUTHORITY\\Authenticated Users:")
    write_marks = ("(F)", "(M)", "(W)", "(D)")
    for line in text.splitlines():
        if any(marker in line for marker in loose_markers) and any(mark in line for mark in write_marks):
            raise IsolatedMigrationError("registry_acl_rejected", committed=False)


def restore_would_reactivate(registry: Path, backup: Path) -> bool:
    """True when the backup would mark a currently revoked fingerprint ACTIVE again."""
    journal = Path(str(registry) + ".revocations.jsonl")
    if not journal.is_file():
        return False
    revoked = set()
    for line in journal.read_text(encoding="utf-8").splitlines():
        if line.strip():
            revoked.add(json.loads(line)["fingerprint"])
    proposed = json.loads((backup / "registry.json").read_text(encoding="utf-8"))
    return any(item.get("lifecycle") == "ACTIVE" and item.get("fingerprint") in revoked for item in proposed["anchors"])
