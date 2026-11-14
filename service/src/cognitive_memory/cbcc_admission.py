# -*- coding: utf-8 -*-
"""Production bootstrap admission.

Disposable bootstrap can still run from a manifest alone. A production-environment
operation needs a signed Operation Approval and a separate signed Execution Permit.
Neither file is sufficient by itself, and neither can open the production database.
The production file remains refused by path and file identity.

Permit consumption is an agent_audit row inside the bootstrap transaction.
A ledger outside the database is appended only after commit. Restoring the
database without that ledger does not by itself re-arm a recorded permit.
Restoring both the database and the ledger is outside this transaction and is
not claimed to be atomic.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from cognitive_memory.bootstrap_bank import (
    PAYLOAD_SHA256,
    PRODUCTION_DB,
    REPO,
    BootstrapError,
    _execute_bootstrap,
    assert_disposable_database,
    _check_database_preconditions,
    crash_point,
    file_identity,
    wait_gate,
    file_sha256,
    git_head,
    load_manifest,
)

BACKUP_ROOT = Path(r"C:\Users\残月Y\AppData\Local\Mnemosyne-M1-R2a\production-backup")
ALLOWED_WRITES = ["agent_audit", "evidences", "memory_banks"]
FORBIDDEN_WRITES = ["agent_grants", "claims", "events", "memories", "outbox", "tms_beliefs"]
APPROVAL_FIELDS = {
    "schema_version",
    "kind",
    "approval_id",
    "target_environment",
    "bank_id",
    "bank_name",
    "owner_principal_id",
    "evidence_payload_sha256",
    "database_identity",
    "logical_fingerprint",
    "migration_ids",
    "code_commit",
    "backup_sha256",
    "window_start",
    "window_end",
    "allowed_writes",
    "forbidden_writes",
    "recovery",
    "rollback",
    "signer_key_id",
}
PERMIT_FIELDS = {
    "schema_version",
    "kind",
    "permit_id",
    "approval_id",
    "target_environment",
    "manifest_sha256",
    "database_identity",
    "logical_fingerprint",
    "migration_ids",
    "code_commit",
    "bank_id",
    "owner_principal_id",
    "evidence_payload_sha256",
    "window_start",
    "window_end",
    "allowed_writes",
    "expected_delta",
    "signer_key_id",
}


def canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def logical_fingerprint(conn: sqlite3.Connection) -> str:
    """Business-state digest. File mtime and SHM mtime are not inputs."""
    try:
        migrations = [row[0] for row in conn.execute("SELECT id FROM schema_migrations ORDER BY id")]
        banks = [row[0] for row in conn.execute("SELECT id FROM memory_banks ORDER BY id")]
        grants = [
            {
                "id": row[0],
                "agent_id": row[1],
                "revision": int(row[2] or 0),
                "active": row[3] is None,
            }
            for row in conn.execute(
                "SELECT id, agent_id, revision, revoked_at FROM agent_grants ORDER BY id"
            )
        ]
        def count(sql: str) -> int:
            return int(conn.execute(sql).fetchone()[0])

        body = {
            "schema": "cbcc-s2-logical-v1",
            "migrations": migrations,
            "banks": banks,
            "grants": grants,
            "counts": {
                "audit": count("SELECT COUNT(*) FROM agent_audit"),
                "banks": len(banks),
                "claims": count("SELECT COUNT(*) FROM claims"),
                "events": count("SELECT COUNT(*) FROM events"),
                "evidences": count("SELECT COUNT(*) FROM evidences"),
                "grants": count("SELECT COUNT(*) FROM agent_grants"),
                "knowledge_nodes": count("SELECT COUNT(*) FROM knowledge_nodes"),
                "memories": count("SELECT COUNT(*) FROM memories"),
                "outbox": count("SELECT COUNT(*) FROM outbox"),
                "outbox_pending": count("SELECT COUNT(*) FROM outbox WHERE status!='delivered'"),
                "principals": count("SELECT COUNT(*) FROM identity_principals"),
                "tasks": count("SELECT COUNT(*) FROM tasks"),
                "tasks_pending": count("SELECT COUNT(*) FROM tasks WHERE status!='done'"),
                "tms_beliefs": count("SELECT COUNT(*) FROM tms_beliefs"),
            },
        }
    except sqlite3.Error as exc:
        raise BootstrapError("schema_mismatch") from exc
    return hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()


def _assert_external(path: Path) -> Path:
    if not path.is_absolute():
        raise BootstrapError("trust_path_refused")
    resolved = path.resolve(strict=False)
    if "Mnemosyne Memory Bank" in str(resolved):
        raise BootstrapError("trust_path_refused")
    for root in (REPO, BACKUP_ROOT, PRODUCTION_DB.parent):
        try:
            resolved.relative_to(root.resolve())
        except ValueError:
            continue
        raise BootstrapError("trust_path_refused")
    return resolved


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _identity_dict(path: Path) -> dict[str, int]:
    found = file_identity(path)
    if found is None:
        raise BootstrapError("database_identity_unreadable")
    return {"volume": found[0], "file_index": found[1]}


def generate_trust(public_path: Path, secret_path: Path, *, scope: str) -> dict[str, str]:
    if scope not in {"disposable", "production"}:
        raise BootstrapError("trust_scope_refused")
    _assert_external(public_path)
    _assert_external(secret_path)
    private = Ed25519PrivateKey.generate()
    secret_raw = private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    public_raw = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    key_id = hashlib.sha256(public_raw).hexdigest()[:16]
    public_path.write_text(json.dumps({
        "schema_version": 1,
        "kind": "cbcc_admission_trust",
        "scope": scope,
        "key_id": key_id,
        "public_key_hex": public_raw.hex(),
    }, indent=2), encoding="utf-8")
    secret_path.write_text(json.dumps({
        "schema_version": 1,
        "kind": "cbcc_admission_secret",
        "scope": scope,
        "key_id": key_id,
        "private_key_hex": secret_raw.hex(),
    }, indent=2), encoding="utf-8")
    return {"key_id": key_id, "scope": scope}


def _load_secret(path: Path) -> tuple[Ed25519PrivateKey, dict[str, Any]]:
    _assert_external(path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError("trust_invalid") from exc
    if not isinstance(payload, dict) or payload.get("kind") != "cbcc_admission_secret":
        raise BootstrapError("trust_invalid")
    if payload.get("scope") not in {"disposable", "production"}:
        raise BootstrapError("trust_invalid")
    try:
        key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(payload["private_key_hex"]))
    except (KeyError, ValueError) as exc:
        raise BootstrapError("trust_invalid") from exc
    return key, payload


def _load_public(path: Path) -> tuple[Ed25519PublicKey, dict[str, Any]]:
    _assert_external(path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError("trust_invalid") from exc
    if not isinstance(payload, dict) or payload.get("kind") != "cbcc_admission_trust":
        raise BootstrapError("trust_invalid")
    if "private_key_hex" in payload or "private" in payload:
        raise BootstrapError("trust_contaminated")
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(payload["public_key_hex"]))
    except (KeyError, ValueError) as exc:
        raise BootstrapError("trust_invalid") from exc
    return key, payload


def sign_payload(payload: dict[str, Any], secret_path: Path) -> dict[str, Any]:
    key, secret = _load_secret(secret_path)
    body = dict(payload)
    body["signer_key_id"] = secret["key_id"]
    if body.get("target_environment") != secret["scope"]:
        raise BootstrapError("trust_scope_mismatch")
    signature = key.sign(canonical(body).encode("utf-8"))
    return {
        "payload": body,
        "signature": {"alg": "Ed25519", "key_id": secret["key_id"], "value": signature.hex()},
    }


def verify_signed(document: dict[str, Any], public_path: Path, *, fields: set[str], kind: str) -> dict[str, Any]:
    key, trust = _load_public(public_path)
    payload = document.get("payload") if isinstance(document, dict) else None
    signature = document.get("signature") if isinstance(document, dict) else None
    if not isinstance(payload, dict) or not isinstance(signature, dict):
        raise BootstrapError("signature_invalid")
    if set(payload) != fields or payload.get("kind") != kind or payload.get("schema_version") != 1:
        raise BootstrapError("approval_invalid" if kind == "operation_approval" else "permit_invalid")
    if payload.get("target_environment") != trust.get("scope"):
        raise BootstrapError("trust_scope_mismatch")
    if payload.get("signer_key_id") != trust.get("key_id") or signature.get("key_id") != trust.get("key_id"):
        raise BootstrapError("signature_invalid")
    if signature.get("alg") != "Ed25519":
        raise BootstrapError("signature_invalid")
    try:
        key.verify(bytes.fromhex(signature.get("value", "")), canonical(payload).encode("utf-8"))
    except (InvalidSignature, ValueError) as exc:
        raise BootstrapError("signature_invalid") from exc
    return payload


def _window_open(payload: dict[str, Any], now: datetime) -> None:
    start = _parse_time(payload.get("window_start"))
    end = _parse_time(payload.get("window_end"))
    if start is None or end is None or not (start <= now < end):
        raise BootstrapError("window_closed")


def _check_lists(payload: dict[str, Any]) -> None:
    if payload.get("allowed_writes") != ALLOWED_WRITES:
        raise BootstrapError("write_set_rejected")
    if payload.get("forbidden_writes") != FORBIDDEN_WRITES:
        raise BootstrapError("write_set_rejected")
    if payload.get("recovery") != "stop_inspect_manual" or payload.get("rollback") != "no_overwrite":
        raise BootstrapError("recovery_rejected")


def _ledger_ids(path: Path) -> set[str]:
    _assert_external(path)
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()}


def _append_ledger(path: Path, permit_id: str) -> None:
    _assert_external(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(permit_id + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _load_json(path: Path, code: str) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError(code) from exc
    if not isinstance(payload, dict):
        raise BootstrapError(code)
    return payload


def _bind_documents(
    *,
    manifest_path: Path,
    approval_path: Path,
    permit_path: Path,
    public_path: Path,
    database: Path,
    backup: Path,
    ledger: Path,
) -> dict[str, Any]:
    database = assert_disposable_database(database)
    manifest_bytes = manifest_path.read_bytes()
    manifest = load_manifest(manifest_path, allow_production=True)
    approval = verify_signed(
        _load_json(approval_path, "approval_invalid"),
        public_path,
        fields=APPROVAL_FIELDS,
        kind="operation_approval",
    )
    permit = verify_signed(
        _load_json(permit_path, "permit_invalid"),
        public_path,
        fields=PERMIT_FIELDS,
        kind="execution_permit",
    )
    if permit["approval_id"] != approval["approval_id"]:
        raise BootstrapError("permit_approval_mismatch")
    shared = (
        "target_environment",
        "bank_id",
        "owner_principal_id",
        "evidence_payload_sha256",
        "database_identity",
        "logical_fingerprint",
        "migration_ids",
        "code_commit",
        "window_start",
        "window_end",
        "allowed_writes",
    )
    for key in shared:
        if permit.get(key) != approval.get(key):
            raise BootstrapError("permit_approval_mismatch")
    if manifest["target_environment"] != approval["target_environment"]:
        raise BootstrapError("environment_refused")
    if manifest["bank_id"] != approval["bank_id"] or manifest["owner_principal_id"] != approval["owner_principal_id"]:
        raise BootstrapError("approval_binding_mismatch")
    if manifest["bank_name"] != approval["bank_name"]:
        raise BootstrapError("approval_binding_mismatch")
    if manifest["test_data"]["payload_sha256"] != approval["evidence_payload_sha256"] or approval["evidence_payload_sha256"] != PAYLOAD_SHA256:
        raise BootstrapError("fixture_refused")
    if list(manifest["expected_migration_ids"]) != list(approval["migration_ids"]):
        raise BootstrapError("schema_mismatch")
    if manifest["expected_code_commit"] != approval["code_commit"] or approval["code_commit"] != git_head():
        raise BootstrapError("commit_mismatch")
    if permit["manifest_sha256"] != hashlib.sha256(manifest_bytes).hexdigest():
        raise BootstrapError("manifest_mismatch")
    if permit["expected_delta"] != {"memory_banks": 1, "evidences": 1, "agent_audit": 2, "agent_grants": 0}:
        raise BootstrapError("permit_invalid")
    _check_lists(approval)
    now = datetime.now(timezone.utc)
    _window_open(approval, now)
    identity = _identity_dict(database)
    if approval["database_identity"] != identity:
        raise BootstrapError("database_identity_mismatch")
    if file_identity(backup) == file_identity(database) or file_identity(backup) == file_identity(PRODUCTION_DB):
        raise BootstrapError("backup_refused")
    if file_sha256(backup) != approval["backup_sha256"]:
        raise BootstrapError("backup_mismatch")
    in_ledger = permit["permit_id"] in _ledger_ids(ledger)
    conn = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        current = logical_fingerprint(conn)
        receipt = conn.execute(
            "SELECT 1 FROM agent_audit WHERE action='cbcc_admission_permit' AND resource=?",
            (permit["permit_id"],),
        ).fetchone()
    finally:
        conn.close()
    if in_ledger and receipt is None:
        raise BootstrapError("permit_ledger_conflict")
    if in_ledger or receipt is not None:
        raise BootstrapError("permit_consumed")
    if current != approval["logical_fingerprint"]:
        raise BootstrapError("fingerprint_mismatch")
    _check_database_preconditions(database, manifest)
    return {
        "database": database,
        "manifest": manifest,
        "approval": approval,
        "permit": permit,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "approval_sha256": hashlib.sha256(approval_path.read_bytes()).hexdigest(),
        "permit_sha256": hashlib.sha256(permit_path.read_bytes()).hexdigest(),
        "manifest_path": manifest_path,
        "approval_path": approval_path,
        "permit_path": permit_path,
        "ledger": ledger,
    }


def _recheck_locked(conn: sqlite3.Connection, bound: dict[str, Any], database: Path) -> None:
    if _identity_dict(database) != bound["approval"]["database_identity"]:
        raise BootstrapError("database_identity_mismatch")
    if hashlib.sha256(bound["manifest_path"].read_bytes()).hexdigest() != bound["manifest_sha256"]:
        raise BootstrapError("manifest_mismatch")
    if hashlib.sha256(bound["approval_path"].read_bytes()).hexdigest() != bound["approval_sha256"]:
        raise BootstrapError("approval_invalid")
    if hashlib.sha256(bound["permit_path"].read_bytes()).hexdigest() != bound["permit_sha256"]:
        raise BootstrapError("permit_invalid")
    if logical_fingerprint(conn) != bound["approval"]["logical_fingerprint"]:
        raise BootstrapError("fingerprint_mismatch")
    if conn.execute(
        "SELECT 1 FROM agent_audit WHERE action='cbcc_admission_permit' AND resource=?",
        (bound["permit"]["permit_id"],),
    ).fetchone():
        raise BootstrapError("permit_consumed")


def verify_admission(
    database: Path,
    manifest_path: Path,
    approval_path: Path,
    permit_path: Path,
    public_path: Path,
    backup: Path,
    ledger: Path,
) -> dict[str, Any]:
    bound = _bind_documents(
        manifest_path=manifest_path,
        approval_path=approval_path,
        permit_path=permit_path,
        public_path=public_path,
        database=database,
        backup=backup,
        ledger=ledger,
    )
    return {
        "ok": True,
        "action": "verify",
        "bank_id": bound["approval"]["bank_id"],
        "permit_id": bound["permit"]["permit_id"],
        "approval_id": bound["approval"]["approval_id"],
        "writes": ALLOWED_WRITES,
        "grants": 0,
    }


def apply_admitted(
    database: Path,
    manifest_path: Path,
    approval_path: Path,
    permit_path: Path,
    public_path: Path,
    backup: Path,
    ledger: Path,
) -> dict[str, Any]:
    bound = _bind_documents(
        manifest_path=manifest_path,
        approval_path=approval_path,
        permit_path=permit_path,
        public_path=public_path,
        database=database,
        backup=backup,
        ledger=ledger,
    )
    crash_point("before_begin")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = sqlite3.connect(bound["database"], timeout=5)
    committed = False
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            raise BootstrapError("database_locked") from exc
        crash_point("after_lock")
        wait_gate("before_recheck")
        _recheck_locked(conn, bound, bound["database"])
        result = _execute_bootstrap(conn, bound["manifest"], now)
        crash_point("before_receipt")
        detail = {
            "approval_id": bound["approval"]["approval_id"],
            "permit_id": bound["permit"]["permit_id"],
            "manifest_sha256": bound["manifest_sha256"],
            "bank_id": bound["approval"]["bank_id"],
            "logical_fingerprint": bound["approval"]["logical_fingerprint"],
            "code_commit": bound["approval"]["code_commit"],
        }
        conn.execute(
            """
            INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
            VALUES (?, ?, 'cbcc_admission_permit', ?, 'consumed', ?, ?)
            """,
            (
                "aaud_s2perm_" + hashlib.sha256(bound["permit"]["permit_id"].encode()).hexdigest()[:12],
                bound["approval"]["owner_principal_id"],
                bound["permit"]["permit_id"],
                json.dumps(detail, ensure_ascii=False),
                now,
            ),
        )
        crash_point("after_receipt")
        _recheck_files(bound)
        crash_point("before_commit")
        if os.environ.get("CBCC_S2_CRASH_AT") == "during_commit":
            def _trace(statement: str) -> None:
                if statement.strip().upper().startswith("COMMIT"):
                    crash_point("during_commit")
            conn.set_trace_callback(_trace)
        conn.commit()
        committed = True
    except BootstrapError:
        conn.rollback()
        raise
    except sqlite3.Error as exc:
        conn.rollback()
        raise BootstrapError("bootstrap_failed") from exc
    finally:
        conn.close()
    crash_point("after_commit")
    crash_point("before_verify")
    state = admission_state(bound["database"], bound["manifest"], bound["permit"]["permit_id"])
    if not state["complete"]:
        raise BootstrapError("admission_incomplete")
    crash_point("after_verify")
    if committed:
        _append_ledger(bound["ledger"], bound["permit"]["permit_id"])
    result["action"] = "admit_apply"
    result["permit_id"] = bound["permit"]["permit_id"]
    result["approval_id"] = bound["approval"]["approval_id"]
    return result


def _recheck_files(bound: dict[str, Any]) -> None:
    if hashlib.sha256(bound["manifest_path"].read_bytes()).hexdigest() != bound["manifest_sha256"]:
        raise BootstrapError("manifest_mismatch")
    approval = _load_json(bound["approval_path"], "approval_invalid")
    permit = _load_json(bound["permit_path"], "permit_invalid")
    if canonical(approval.get("payload", {})) != canonical(bound["approval"]):
        raise BootstrapError("approval_invalid")
    if canonical(permit.get("payload", {})) != canonical(bound["permit"]):
        raise BootstrapError("permit_invalid")


def admission_state(database: Path, manifest: dict[str, Any], permit_id: str) -> dict[str, Any]:
    database = assert_disposable_database(database)
    conn = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        bank = conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (manifest["bank_id"],)).fetchone()
        evidence = conn.execute(
            "SELECT 1 FROM evidences WHERE bank_id=? AND source_type=?",
            (manifest["bank_id"], "synthetic_cbcc_s2_fixture"),
        ).fetchone()
        audit = conn.execute(
            "SELECT 1 FROM agent_audit WHERE action='cbcc_s2_bootstrap' AND resource=?",
            (manifest["bank_id"],),
        ).fetchone()
        permit = conn.execute(
            "SELECT 1 FROM agent_audit WHERE action='cbcc_admission_permit' AND resource=?",
            (permit_id,),
        ).fetchone()
    finally:
        conn.close()
    present = [bank is not None, evidence is not None, audit is not None, permit is not None]
    return {
        "integrity": integrity,
        "complete": all(present),
        "empty": not any(present),
        "bank": bank is not None,
        "evidence": evidence is not None,
        "audit": audit is not None,
        "permit": permit is not None,
    }
