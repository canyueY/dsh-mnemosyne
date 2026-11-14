# -*- coding: utf-8 -*-
"""One-shot isolated test-bank bootstrap.

This tool is not the memory service. It does not start open or restricted mode,
and it does not add a bank-creation capability to the restricted whitelist.
It refuses the production database by path and by file identity.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PRODUCTION_DB = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db")
PRODUCTION_MARKER = "Mnemosyne Memory Bank"
RESERVED_BANKS = frozenset({"personal", "projects", "knowledge", "shared", "public", "system"})
BANK_ID_RE = re.compile(r"^cbcc-s2-isolation-[0-9]{8}T[0-9]{6}Z$")
PAYLOAD = "synthetic_cbcc_s2_fixture"
PAYLOAD_SHA256 = hashlib.sha256(PAYLOAD.encode("utf-8")).hexdigest()
REPO = Path(__file__).resolve().parents[3]


class BootstrapError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_identity(path: Path) -> tuple[int, int] | None:
    """Volume and file index. Returns None when the file cannot be opened."""
    kernel = ctypes.windll.kernel32
    handle = kernel.CreateFileW(str(path), 0x80, 7, None, 3, 0x80, None)
    if handle in (-1, 0xFFFFFFFF):
        return None

    class Info(ctypes.Structure):
        _fields_ = [
            ("attributes", ctypes.c_uint32),
            ("create_low", ctypes.c_uint32),
            ("create_high", ctypes.c_uint32),
            ("access_low", ctypes.c_uint32),
            ("access_high", ctypes.c_uint32),
            ("write_low", ctypes.c_uint32),
            ("write_high", ctypes.c_uint32),
            ("volume", ctypes.c_uint32),
            ("size_high", ctypes.c_uint32),
            ("size_low", ctypes.c_uint32),
            ("links", ctypes.c_uint32),
            ("index_high", ctypes.c_uint32),
            ("index_low", ctypes.c_uint32),
        ]

    info = Info()
    try:
        if not kernel.GetFileInformationByHandle(handle, ctypes.byref(info)):
            return None
        return int(info.volume), (int(info.index_high) << 32) | int(info.index_low)
    finally:
        kernel.CloseHandle(handle)


def assert_disposable_database(path: Path) -> Path:
    """Refuse the production file, its aliases, and any symlink along the path."""
    if not path.is_absolute():
        raise BootstrapError("database_path_not_absolute")
    cursor = path
    for candidate in [path, *path.parents]:
        if candidate.is_symlink():
            raise BootstrapError("symlink_refused")
        if candidate == cursor.anchor:
            break
    resolved = path.resolve(strict=False)
    if PRODUCTION_MARKER in str(resolved):
        raise BootstrapError("production_database_refused")
    if resolved == PRODUCTION_DB.resolve(strict=False):
        raise BootstrapError("production_database_refused")
    if not path.is_file():
        raise BootstrapError("database_missing")
    target = file_identity(path)
    protected = file_identity(PRODUCTION_DB) if PRODUCTION_DB.is_file() else None
    if target is not None and protected is not None and target == protected:
        raise BootstrapError("production_database_refused")
    return resolved


def git_head() -> str:
    try:
        return subprocess.check_output(
            ["git", "-C", str(REPO), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BootstrapError("commit_unreadable") from exc


def wait_gate(point: str) -> None:
    """Optional parent/child barrier. Unset means the step continues."""
    if os.environ.get("CBCC_S2_GATE") != point:
        return
    ready = Path(os.environ["CBCC_S2_GATE_READY"])
    ready.write_text(point, encoding="utf-8")
    flag = Path(os.environ["CBCC_S2_GATE_FLAG"])
    deadline = time.time() + 20
    while time.time() < deadline:
        if flag.exists():
            return
        time.sleep(0.05)
    os._exit(92)


def crash_point(point: str) -> None:
    """Terminate the process at a named step. Unset means the step continues.

    This is a process exit, not an exception. It exists so crash tests can
    observe SQLite rollback. Apply never sets it.
    """
    hold = os.environ.get("CBCC_S2_CRASH_HOLD", "")
    wanted = os.environ.get("CBCC_S2_CRASH_AT", "")
    if point != wanted and point != hold:
        return
    marker = os.environ.get("CBCC_S2_CRASH_MARKER", "")
    if marker:
        handle = Path(marker).open("w", encoding="utf-8")
        try:
            handle.write(point)
            handle.flush()
            os.fsync(handle.fileno())
        finally:
            handle.close()
    if point == hold:
        time.sleep(30)
        return
    os._exit(91)


def load_manifest(path: Path, *, allow_production: bool = False) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError("manifest_invalid") from exc
    if not isinstance(payload, dict):
        raise BootstrapError("manifest_invalid")
    required = {
        "schema_version",
        "operation",
        "request_id",
        "target_environment",
        "expected_database_fingerprint",
        "expected_migration_ids",
        "expected_code_commit",
        "bank_id",
        "bank_name",
        "purpose",
        "owner_principal_id",
        "allowed_test_permissions",
        "test_data",
        "expires_at",
        "approval",
    }
    if set(payload) != required:
        raise BootstrapError("manifest_invalid")
    if payload.get("schema_version") != 1:
        raise BootstrapError("manifest_invalid")
    if payload.get("operation") != "cbcc_s2_test_bank_bootstrap":
        raise BootstrapError("manifest_invalid")
    if not isinstance(payload.get("request_id"), str) or len(payload["request_id"]) < 8:
        raise BootstrapError("manifest_invalid")
    environment = payload.get("target_environment")
    if environment == "disposable":
        pass
    elif environment == "production" and allow_production:
        pass
    else:
        raise BootstrapError("environment_refused")
    bank_id = payload.get("bank_id")
    if not isinstance(bank_id, str) or bank_id in RESERVED_BANKS or not BANK_ID_RE.fullmatch(bank_id):
        raise BootstrapError("bank_refused")
    if "*" in bank_id or not isinstance(payload.get("bank_name"), str) or not payload["bank_name"].strip():
        raise BootstrapError("bank_refused")
    if payload.get("purpose") != "cbcc_s2_isolation_test":
        raise BootstrapError("manifest_invalid")
    if not isinstance(payload.get("owner_principal_id"), str) or not payload["owner_principal_id"].strip():
        raise BootstrapError("owner_refused")
    if payload.get("allowed_test_permissions") != ["memory.read"]:
        raise BootstrapError("permission_refused")
    test_data = payload.get("test_data")
    if not isinstance(test_data, dict):
        raise BootstrapError("fixture_refused")
    if test_data.get("synthetic_only") is not True or test_data.get("evidence_count") != 1:
        raise BootstrapError("fixture_refused")
    if test_data.get("source") != PAYLOAD or test_data.get("payload_sha256") != PAYLOAD_SHA256:
        raise BootstrapError("fixture_refused")
    approval = payload.get("approval")
    if not isinstance(approval, dict) or approval.get("required") is not True:
        raise BootstrapError("approval_required")
    reference = approval.get("approval_reference")
    if not isinstance(reference, str) or len(reference.strip()) < 4:
        raise BootstrapError("approval_required")
    expires = _parse_time(payload.get("expires_at"))
    if expires is None or expires <= datetime.now(timezone.utc):
        raise BootstrapError("manifest_expired")
    if not isinstance(payload.get("expected_migration_ids"), list) or not payload["expected_migration_ids"]:
        raise BootstrapError("schema_mismatch")
    commit = payload.get("expected_code_commit")
    if not isinstance(commit, str) or commit != git_head():
        raise BootstrapError("commit_mismatch")
    return payload


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _ro(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON")
    return conn


def _migrations(conn: sqlite3.Connection) -> list[str]:
    return [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]


def _check_database_preconditions(path: Path, manifest: dict[str, Any]) -> None:
    if file_sha256(path) != manifest["expected_database_fingerprint"]:
        raise BootstrapError("fingerprint_mismatch")
    conn = _ro(path)
    try:
        if _migrations(conn) != list(manifest["expected_migration_ids"]):
            raise BootstrapError("schema_mismatch")
        owner = conn.execute(
            "SELECT kind FROM identity_principals WHERE id=?",
            (manifest["owner_principal_id"],),
        ).fetchone()
        if owner is None:
            raise BootstrapError("owner_missing")
        if owner[0] != "agent":
            raise BootstrapError("owner_forbidden")
        active = conn.execute(
            "SELECT 1 FROM agent_grants WHERE agent_id=? AND revoked_at IS NULL",
            (manifest["owner_principal_id"],),
        ).fetchone()
        if active is not None:
            raise BootstrapError("owner_forbidden")
        if conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (manifest["bank_id"],)).fetchone():
            raise BootstrapError("bank_exists")
    finally:
        conn.close()


def _evidence_id(request_id: str) -> str:
    return "evd_s2boot_" + hashlib.sha256(request_id.encode("utf-8")).hexdigest()[:12]


def _fingerprint() -> str:
    raw = f"{PAYLOAD}|{PAYLOAD}|{PAYLOAD}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def plan(database: Path, manifest_path: Path) -> dict[str, Any]:
    database = assert_disposable_database(database)
    manifest = load_manifest(manifest_path)
    _check_database_preconditions(database, manifest)
    return {
        "ok": True,
        "action": "plan",
        "bank_id": manifest["bank_id"],
        "evidence_id": _evidence_id(manifest["request_id"]),
        "owner_principal_id": manifest["owner_principal_id"],
        "writes": ["memory_banks", "evidences", "agent_audit"],
        "grants": 0,
    }


def verify(database: Path, manifest_path: Path) -> dict[str, Any]:
    preview = plan(database, manifest_path)
    preview["action"] = "verify"
    return preview


def _execute_bootstrap(conn: sqlite3.Connection, manifest: dict[str, Any], now: str) -> dict[str, Any]:
    """Insert the bank, synthetic evidence, and bootstrap audit. Caller owns the transaction."""
    bank_id = manifest["bank_id"]
    owner = manifest["owner_principal_id"]
    evidence_id = _evidence_id(manifest["request_id"])
    if conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (bank_id,)).fetchone():
        raise BootstrapError("bank_exists")
    owner_row = conn.execute(
        "SELECT kind FROM identity_principals WHERE id=?",
        (owner,),
    ).fetchone()
    if owner_row is None:
        raise BootstrapError("owner_missing")
    if owner_row[0] != "agent":
        raise BootstrapError("owner_forbidden")
    if conn.execute(
        "SELECT 1 FROM agent_grants WHERE agent_id=? AND revoked_at IS NULL",
        (owner,),
    ).fetchone():
        raise BootstrapError("owner_forbidden")
    metadata = {
        "purpose": "cbcc_s2_isolation_test",
        "lifecycle": "INITIALIZED",
        "owner_principal_id": owner,
        "request_id": manifest["request_id"],
        "synthetic_only": True,
        "default_authority": False,
    }
    # owner_id records the manifest owner. authorized_grants is not an issued
    # agent grant; it is the existing object-scope ceiling for that one bank.
    security = {
        "owner_id": owner,
        "authorized_grants": [f"bank:{bank_id}"],
        "purpose": "cbcc_s2_isolation_test",
    }
    evidence_meta = {"synthetic": True, "source": PAYLOAD, "text": PAYLOAD}
    detail = {
        "request_id": manifest["request_id"],
        "bank_id": bank_id,
        "evidence_id": evidence_id,
        "payload_sha256": PAYLOAD_SHA256,
        "approval_reference": manifest["approval"]["approval_reference"],
    }
    conn.execute(
        """
        INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at)
        VALUES (?, ?, '', ?, ?, ?)
        """,
        (bank_id, manifest["bank_name"], json.dumps(metadata, ensure_ascii=False), now, now),
    )
    crash_point("after_bank")
    conn.execute(
        """
        INSERT INTO evidences(
          id, bank_id, source_type, source_ref, fingerprint, provenance_status,
          independence_key, root_source_id, producer, role_hint, validation_state,
          security_json, chain_json, metadata_json, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, 'partial', ?, ?, ?, 'support', 'unverified', ?, '[]', ?, ?, ?)
        """,
        (
            evidence_id,
            bank_id,
            PAYLOAD,
            PAYLOAD,
            _fingerprint(),
            hashlib.sha256(f"{PAYLOAD}|cbcc-s2-bootstrap|{PAYLOAD}".encode()).hexdigest()[:32],
            PAYLOAD,
            "cbcc-s2-bootstrap",
            json.dumps(security, ensure_ascii=False),
            json.dumps(evidence_meta, ensure_ascii=False),
            now,
            now,
        ),
    )
    crash_point("after_evidence")
    conn.execute(
        """
        INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
        VALUES (?, ?, 'cbcc_s2_bootstrap', ?, 'ok', ?, ?)
        """,
        (
            "aaud_s2boot_" + hashlib.sha256(manifest["request_id"].encode()).hexdigest()[:12],
            owner,
            bank_id,
            json.dumps(detail, ensure_ascii=False),
            now,
        ),
    )
    crash_point("after_audit")
    return {
        "ok": True,
        "bank_id": bank_id,
        "evidence_id": evidence_id,
        "request_id": manifest["request_id"],
    }


def apply(database: Path, manifest_path: Path) -> dict[str, Any]:
    database = assert_disposable_database(database)
    manifest = load_manifest(manifest_path)
    _check_database_preconditions(database, manifest)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = sqlite3.connect(database)
    try:
        conn.execute("BEGIN IMMEDIATE")
        result = _execute_bootstrap(conn, manifest, now)
        conn.commit()
    except BootstrapError:
        conn.rollback()
        raise
    except sqlite3.Error as exc:
        conn.rollback()
        raise BootstrapError("bootstrap_failed") from exc
    finally:
        conn.close()
    result["action"] = "apply"
    return result


def inspect(database: Path, manifest_path: Path) -> dict[str, Any]:
    database = assert_disposable_database(database)
    manifest = load_manifest(manifest_path, allow_production=True)
    conn = _ro(database)
    try:
        bank = conn.execute(
            "SELECT metadata_json FROM memory_banks WHERE id=?",
            (manifest["bank_id"],),
        ).fetchone()
        evidence = conn.execute(
            "SELECT bank_id, source_type FROM evidences WHERE id=?",
            (_evidence_id(manifest["request_id"]),),
        ).fetchone()
        audit = conn.execute(
            "SELECT action, decision FROM agent_audit WHERE resource=? AND action='cbcc_s2_bootstrap'",
            (manifest["bank_id"],),
        ).fetchone()
    finally:
        conn.close()
    if bank is None or evidence is None or audit is None:
        raise BootstrapError("bootstrap_missing")
    meta = json.loads(bank[0] or "{}")
    return {
        "ok": True,
        "action": "inspect",
        "lifecycle": meta.get("lifecycle"),
        "owner_principal_id": meta.get("owner_principal_id"),
        "evidence_bank": evidence[0],
        "evidence_source": evidence[1],
        "audit": audit[0],
    }


def retire(database: Path, manifest_path: Path) -> dict[str, Any]:
    database = assert_disposable_database(database)
    manifest = load_manifest(manifest_path, allow_production=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = sqlite3.connect(database)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT metadata_json FROM memory_banks WHERE id=?",
            (manifest["bank_id"],),
        ).fetchone()
        if row is None:
            raise BootstrapError("bootstrap_missing")
        meta = json.loads(row[0] or "{}")
        if meta.get("request_id") != manifest["request_id"]:
            raise BootstrapError("bootstrap_missing")
        for banks_json, revoked_at in conn.execute("SELECT banks_json, revoked_at FROM agent_grants"):
            if revoked_at:
                continue
            try:
                banks = json.loads(banks_json or "[]")
            except json.JSONDecodeError:
                banks = []
            if manifest["bank_id"] in banks:
                raise BootstrapError("active_grant_blocks_retire")
        meta["lifecycle"] = "RETIRED"
        meta["retired_at"] = now
        conn.execute(
            "UPDATE memory_banks SET metadata_json=?, updated_at=? WHERE id=?",
            (json.dumps(meta, ensure_ascii=False), now, manifest["bank_id"]),
        )
        conn.execute(
            """
            INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
            VALUES (?, ?, 'cbcc_s2_retire', ?, 'ok', ?, ?)
            """,
            (
                "aaud_s2ret_" + hashlib.sha256((manifest["request_id"] + now).encode()).hexdigest()[:12],
                manifest["owner_principal_id"],
                manifest["bank_id"],
                json.dumps({"request_id": manifest["request_id"]}, ensure_ascii=False),
                now,
            ),
        )
        conn.commit()
    except BootstrapError:
        conn.rollback()
        raise
    except sqlite3.Error as exc:
        conn.rollback()
        raise BootstrapError("retire_failed") from exc
    finally:
        conn.close()
    return {"ok": True, "action": "retire", "bank_id": manifest["bank_id"], "lifecycle": "RETIRED"}
