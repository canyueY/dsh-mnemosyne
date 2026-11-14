# -*- coding: utf-8 -*-
"""Trust registry, split signing roles, and a consumption record outside SQLite.

Private keys are stored in the Windows credential vault. They are not written to
git, the memory database, backups, logs, or audit payloads, and they are not
accepted on the command line. The vault is per Windows user: one person who can
read both credentials still holds both roles. The process latch stops one
process from using both signing roles, which is not the same as two people.

The consumption record lives in that vault. Restoring the SQLite file or a
sidecar ledger does not restore it. Restoring or deleting the vault itself is a
separate recovery domain and is not claimed to be atomic with SQLite.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import secrets
import sqlite3
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from cognitive_memory.bootstrap_bank import (
    BootstrapError,
    _check_database_preconditions,
    _execute_bootstrap,
    assert_disposable_database,
    crash_point,
    file_identity,
    file_sha256,
    git_head,
    load_manifest,
    wait_gate,
)
from cognitive_memory.cbcc_admission import (
    ALLOWED_WRITES,
    APPROVAL_FIELDS,
    FORBIDDEN_WRITES,
    PERMIT_FIELDS,
    _identity_dict,
    _recheck_files,
    admission_state,
    canonical,
    logical_fingerprint,
)

_ROLES: set[str] = set()
_SIGNING = frozenset({"operation_approver", "permit_issuer"})


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def assume_role(role: str) -> None:
    """One process may sign for one role. Executor and auditor never sign."""
    if role not in {"operation_approver", "permit_issuer", "executor", "auditor"}:
        raise BootstrapError("role_rejected")
    if role in _SIGNING and (_SIGNING & _ROLES) - {role}:
        raise BootstrapError("role_conflict")
    if role in _SIGNING and ({"executor", "auditor"} & _ROLES):
        raise BootstrapError("role_conflict")
    if role in {"executor", "auditor"} and (_SIGNING & _ROLES):
        raise BootstrapError("role_conflict")
    _ROLES.add(role)


def _prefix() -> str:
    prefix = os.environ.get("CBCC_S2_CRED_PREFIX", "CBCC-S2-Lab")
    if "Prod" in prefix or "production" in prefix.lower():
        raise BootstrapError("production_credential_refused")
    if not prefix.startswith("CBCC-S2-Lab"):
        raise BootstrapError("credential_prefix_refused")
    return prefix


class _FileTime(ctypes.Structure):
    _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]


class _Cred(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FileTime),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.c_void_p),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


def _advapi():
    lib = ctypes.WinDLL("advapi32", use_last_error=True)
    lib.CredWriteW.argtypes = [ctypes.POINTER(_Cred), wintypes.DWORD]
    lib.CredWriteW.restype = wintypes.BOOL
    lib.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_Cred))]
    lib.CredReadW.restype = wintypes.BOOL
    lib.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    lib.CredDeleteW.restype = wintypes.BOOL
    lib.CredFree.argtypes = [ctypes.c_void_p]
    return lib


def _target(kind: str, ident: str) -> str:
    return f"{_prefix()}/{kind}/{ident}"


def _cred_put(kind: str, ident: str, payload: bytes) -> None:
    buf = ctypes.create_string_buffer(payload)
    cred = _Cred()
    cred.Type = 1
    cred.TargetName = _target(kind, ident)
    cred.CredentialBlobSize = len(payload)
    cred.CredentialBlob = ctypes.addressof(buf)
    cred.Persist = 1
    cred.UserName = "cbcc-s2"
    if not _advapi().CredWriteW(ctypes.byref(cred), 0):
        raise BootstrapError("consumption_registry_unavailable")


def _cred_get(kind: str, ident: str) -> bytes | None:
    out = ctypes.POINTER(_Cred)()
    lib = _advapi()
    if not lib.CredReadW(_target(kind, ident), 1, 0, ctypes.byref(out)):
        if ctypes.get_last_error() == 1168:
            return None
        raise BootstrapError("consumption_registry_unavailable")
    try:
        return ctypes.string_at(out.contents.CredentialBlob, out.contents.CredentialBlobSize)
    finally:
        lib.CredFree(out)


def _cred_delete(kind: str, ident: str) -> None:
    _advapi().CredDeleteW(_target(kind, ident), 1, 0)


def load_registry(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise BootstrapError("trust_unregistered")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BootstrapError("trust_invalid") from exc
    if not isinstance(payload, dict) or payload.get("kind") != "cbcc_trust_registry":
        raise BootstrapError("trust_invalid")
    return payload


def _save_registry(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def enroll_anchor(
    registry_path: Path,
    *,
    purpose: str,
    scope: str,
    valid_from: str,
    valid_until: str,
    issuer_role: str,
) -> dict[str, str]:
    """Create a key in the vault and append its public half to the registry."""
    if scope == "production":
        raise BootstrapError("production_enrollment_blocked")
    if scope != "disposable":
        raise BootstrapError("trust_scope_refused")
    expected = {"operation_approval": "operation_approver", "execution_permit": "permit_issuer"}
    if expected.get(purpose) != issuer_role:
        raise BootstrapError("trust_purpose_rejected")
    private = Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fingerprint = hashlib.sha256(public).hexdigest()
    anchor_id = "cta_" + fingerprint[:16]
    registry = load_registry(registry_path) if registry_path.is_file() else {
        "schema_version": 1,
        "kind": "cbcc_trust_registry",
        "revision": 0,
        "anchors": [],
    }
    if any(item.get("fingerprint") == fingerprint for item in registry["anchors"]):
        raise BootstrapError("trust_purpose_rejected")
    if any(item.get("purpose") == purpose and item.get("scope") == scope and not item.get("revoked_at") for item in registry["anchors"]):
        raise BootstrapError("trust_purpose_rejected")
    secret = private.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    _cred_put("key", anchor_id, secret)
    registry["revision"] = int(registry["revision"]) + 1
    registry["anchors"].append({
        "anchor_id": anchor_id,
        "public_key_hex": public.hex(),
        "fingerprint": fingerprint,
        "purpose": purpose,
        "issuer_role": issuer_role,
        "created_at": _now(),
        "valid_from": valid_from,
        "valid_until": valid_until,
        "revoked_at": None,
        "revision": registry["revision"],
        "scope": scope,
        "audit_ref": "trust-reg-" + anchor_id,
    })
    _save_registry(registry_path, registry)
    return {"anchor_id": anchor_id, "fingerprint": fingerprint, "purpose": purpose}


def revoke_anchor(registry_path: Path, anchor_id: str) -> dict[str, Any]:
    registry = load_registry(registry_path)
    found = None
    for item in registry["anchors"]:
        if item["anchor_id"] == anchor_id:
            found = item
    if found is None:
        raise BootstrapError("trust_unregistered")
    if found.get("revoked_at"):
        raise BootstrapError("trust_revoked")
    registry["revision"] = int(registry["revision"]) + 1
    found["revoked_at"] = _now()
    found["revision"] = registry["revision"]
    _save_registry(registry_path, registry)
    return {"anchor_id": anchor_id, "revoked_at": found["revoked_at"], "registry_revision": registry["revision"]}


def _active_anchor(registry: dict[str, Any], anchor_id: str, purpose: str) -> dict[str, Any]:
    matches = [item for item in registry["anchors"] if item.get("anchor_id") == anchor_id]
    if not matches:
        raise BootstrapError("trust_unregistered")
    item = matches[-1]
    if item.get("purpose") != purpose:
        raise BootstrapError("trust_purpose_rejected")
    if any(
        other.get("fingerprint") == item.get("fingerprint") and other.get("purpose") != item.get("purpose")
        for other in registry["anchors"]
    ):
        raise BootstrapError("trust_purpose_rejected")
    if item.get("revoked_at"):
        raise BootstrapError("trust_revoked")
    now = datetime.now(timezone.utc)
    if now < _parse(item["valid_from"]) or now >= _parse(item["valid_until"]):
        raise BootstrapError("trust_expired")
    return item


def sign_with_anchor(registry_path: Path, anchor_id: str, payload: dict[str, Any], *, purpose: str) -> dict[str, Any]:
    role = "operation_approver" if purpose == "operation_approval" else "permit_issuer"
    assume_role(role)
    registry = load_registry(registry_path)
    anchor = _active_anchor(registry, anchor_id, purpose)
    raw = _cred_get("key", anchor_id)
    if not raw:
        raise BootstrapError("trust_unregistered")
    key = Ed25519PrivateKey.from_private_bytes(raw)
    body = dict(payload)
    body["signer_key_id"] = anchor_id
    if body.get("target_environment") != anchor["scope"]:
        raise BootstrapError("trust_scope_mismatch")
    signature = key.sign(canonical(body).encode("utf-8"))
    return {"payload": body, "signature": {"alg": "Ed25519", "key_id": anchor_id, "value": signature.hex()}}


def verify_with_registry(document: dict[str, Any], registry_path: Path, *, fields: set[str], purpose: str) -> dict[str, Any]:
    registry = load_registry(registry_path)
    payload = document.get("payload") if isinstance(document, dict) else None
    signature = document.get("signature") if isinstance(document, dict) else None
    if not isinstance(payload, dict) or not isinstance(signature, dict):
        raise BootstrapError("signature_invalid")
    kind = "operation_approval" if purpose == "operation_approval" else "execution_permit"
    if set(payload) != fields or payload.get("kind") != kind or payload.get("schema_version") != 1:
        raise BootstrapError("approval_invalid" if purpose == "operation_approval" else "permit_invalid")
    anchor = _active_anchor(registry, str(payload.get("signer_key_id") or ""), purpose)
    if signature.get("key_id") != anchor["anchor_id"] or signature.get("alg") != "Ed25519":
        raise BootstrapError("signature_invalid")
    if payload.get("target_environment") != anchor["scope"]:
        raise BootstrapError("trust_scope_mismatch")
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor["public_key_hex"]))
        key.verify(bytes.fromhex(signature.get("value", "")), canonical(payload).encode("utf-8"))
    except (InvalidSignature, ValueError) as exc:
        raise BootstrapError("signature_invalid") from exc
    return payload


def read_consumption(permit_id: str) -> dict[str, Any] | None:
    raw = _cred_get("permit", permit_id)
    if raw is None:
        return None
    try:
        payload = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise BootstrapError("consumption_conflict") from exc
    return payload if isinstance(payload, dict) else None


def _write_consumption(record: dict[str, Any]) -> None:
    _cred_put("permit", record["permit_id"], json.dumps(record, ensure_ascii=False).encode("utf-8"))


def reserve_permit(binding: dict[str, Any]) -> str:
    permit_id = binding["permit_id"]
    current = read_consumption(permit_id)
    if current is not None:
        _block_existing(current, binding)
    holder = secrets.token_hex(16)
    record = {
        "permit_id": permit_id,
        "approval_id": binding["approval_id"],
        "manifest_sha256": binding["manifest_sha256"],
        "database_identity": binding["database_identity"],
        "operation": "cbcc_s2_test_bank_bootstrap",
        "state": "RESERVED",
        "created_at": _now(),
        "updated_at": _now(),
        "commit_evidence": None,
        "recovery_status": "none",
        "holder": holder,
    }
    _write_consumption(record)
    seen = read_consumption(permit_id)
    if not seen or seen.get("holder") != holder:
        raise BootstrapError("reconcile_required")
    return holder


def _block_existing(current: dict[str, Any], binding: dict[str, Any]) -> None:
    if current.get("manifest_sha256") != binding["manifest_sha256"] or current.get("database_identity") != binding["database_identity"]:
        raise BootstrapError("consumption_conflict")
    state = current.get("state")
    if state == "COMMITTED":
        raise BootstrapError("permit_consumed")
    if state == "ABORTED":
        raise BootstrapError("permit_aborted")
    if state in {"RESERVED", "EXECUTING"}:
        current["state"] = "RECONCILE_REQUIRED"
        current["recovery_status"] = "required"
        current["updated_at"] = _now()
        _write_consumption(current)
        raise BootstrapError("reconcile_required")
    if state == "RECONCILE_REQUIRED":
        raise BootstrapError("reconcile_required")
    raise BootstrapError("consumption_conflict")


def _transition(permit_id: str, holder: str, state: str, evidence: dict[str, Any] | None = None) -> None:
    current = read_consumption(permit_id)
    if not current or current.get("holder") != holder:
        raise BootstrapError("reconcile_required")
    if current.get("state") == "RECONCILE_REQUIRED":
        raise BootstrapError("reconcile_required")
    current["state"] = state
    current["updated_at"] = _now()
    if evidence is not None:
        current["commit_evidence"] = evidence
        current["recovery_status"] = "resolved"
    _write_consumption(current)


def mark_reconcile(permit_id: str) -> None:
    current = read_consumption(permit_id)
    if not current:
        raise BootstrapError("consumption_conflict")
    if current.get("state") == "COMMITTED":
        return
    current["state"] = "RECONCILE_REQUIRED"
    current["recovery_status"] = "required"
    current["updated_at"] = _now()
    _write_consumption(current)


def reconcile_permit(database: Path, manifest: dict[str, Any], permit_id: str) -> dict[str, Any]:
    """Read-only about new business rows. It only updates the external state."""
    assume_role("auditor")
    current = read_consumption(permit_id)
    if not current:
        raise BootstrapError("consumption_conflict")
    state = admission_state(database, manifest, permit_id)
    if state["complete"] and state["integrity"] == "ok":
        current["state"] = "COMMITTED"
        current["recovery_status"] = "resolved"
        current["commit_evidence"] = {"bank_id": manifest["bank_id"], "integrity": "ok"}
        current["updated_at"] = _now()
        _write_consumption(current)
        return {"ok": True, "state": "COMMITTED"}
    if state["empty"] and state["integrity"] == "ok" and current.get("state") == "RECONCILE_REQUIRED":
        return {"ok": False, "state": "RECONCILE_REQUIRED", "sqlite_empty": True}
    current["state"] = "RECONCILE_REQUIRED"
    current["recovery_status"] = "required"
    current["updated_at"] = _now()
    _write_consumption(current)
    return {"ok": False, "state": "RECONCILE_REQUIRED", "sqlite_empty": state["empty"]}


def abort_permit(database: Path, manifest: dict[str, Any], permit_id: str) -> dict[str, Any]:
    """Abort only when SQLite shows no bootstrap rows. Process exit is not enough."""
    assume_role("auditor")
    state = admission_state(database, manifest, permit_id)
    if not state["empty"]:
        raise BootstrapError("reconcile_required")
    current = read_consumption(permit_id)
    if not current or current.get("state") != "RECONCILE_REQUIRED":
        raise BootstrapError("reconcile_required")
    current["state"] = "ABORTED"
    current["recovery_status"] = "resolved"
    current["updated_at"] = _now()
    _write_consumption(current)
    return {"ok": True, "state": "ABORTED"}


def forget_consumption(permit_id: str) -> None:
    """Test cleanup. Production enrollment never calls this."""
    _cred_delete("permit", permit_id)
    _cred_delete("key", permit_id)


def register_test_owner(db: Any, agent_id: str) -> dict[str, Any]:
    """Separate from bootstrap. Registration does not issue a token or a grant."""
    from cognitive_memory.identity.grants import register_agent

    result = register_agent(
        db,
        agent_id=agent_id,
        display_name="cbcc-s2-test-owner",
        metadata={"purpose": "cbcc_s2_test_owner", "lifecycle": "REGISTERED", "default_authority": False},
    )
    return {
        "registered": True,
        "authorized": result.get("authorized"),
        "lifecycle": "REGISTERED",
        "agent_id": result["principal"]["id"],
    }


def mark_owner_available(db: Any, agent_id: str) -> dict[str, Any]:
    _set_lifecycle(db, agent_id, "AVAILABLE_FOR_BOOTSTRAP", required="REGISTERED")
    return {"agent_id": agent_id, "lifecycle": "AVAILABLE_FOR_BOOTSTRAP", "authorized": False}


def disable_test_owner(db: Any, agent_id: str) -> dict[str, Any]:
    """Governance mark only. The service has no agent-disabled column."""
    _set_lifecycle(db, agent_id, "DISABLED", required=None)
    return {"agent_id": agent_id, "lifecycle": "DISABLED", "service_enforced": False}


def _set_lifecycle(db: Any, agent_id: str, lifecycle: str, required: str | None) -> None:
    with db.exclusive() as conn:
        row = conn.execute("SELECT metadata_json, kind FROM identity_principals WHERE id=?", (agent_id,)).fetchone()
        if row is None or row[1] != "agent":
            raise BootstrapError("owner_missing")
        meta = json.loads(row[0] or "{}")
        if meta.get("purpose") != "cbcc_s2_test_owner":
            raise BootstrapError("owner_forbidden")
        if required and meta.get("lifecycle") != required:
            raise BootstrapError("owner_forbidden")
        if conn.execute("SELECT 1 FROM agent_grants WHERE agent_id=? AND revoked_at IS NULL", (agent_id,)).fetchone():
            raise BootstrapError("owner_forbidden")
    meta["lifecycle"] = lifecycle
    with db.transaction() as conn:
        conn.execute(
            "UPDATE identity_principals SET metadata_json=?, updated_at=? WHERE id=?",
            (json.dumps(meta, ensure_ascii=False), _now(), agent_id),
        )


def _owner_ready(conn: sqlite3.Connection, agent_id: str) -> None:
    row = conn.execute("SELECT kind, metadata_json FROM identity_principals WHERE id=?", (agent_id,)).fetchone()
    if row is None:
        raise BootstrapError("owner_missing")
    if row[0] != "agent":
        raise BootstrapError("owner_forbidden")
    meta = json.loads(row[1] or "{}")
    if meta.get("lifecycle") == "DISABLED":
        raise BootstrapError("owner_disabled")
    if meta.get("purpose") != "cbcc_s2_test_owner" or meta.get("lifecycle") != "AVAILABLE_FOR_BOOTSTRAP":
        raise BootstrapError("owner_not_prepared")


def apply_governed(
    database: Path,
    manifest_path: Path,
    approval_path: Path,
    permit_path: Path,
    registry_path: Path,
    backup: Path,
) -> dict[str, Any]:
    """Executor path. This function does not sign and does not enroll keys."""
    assume_role("executor")
    from cognitive_memory.cbcc_admission import _check_lists, _load_json, _window_open

    database = assert_disposable_database(database)
    manifest_bytes = manifest_path.read_bytes()
    manifest = load_manifest(manifest_path, allow_production=True)
    approval = verify_with_registry(_load_json(approval_path, "approval_invalid"), registry_path, fields=APPROVAL_FIELDS, purpose="operation_approval")
    permit = verify_with_registry(_load_json(permit_path, "permit_invalid"), registry_path, fields=PERMIT_FIELDS, purpose="execution_permit")
    if approval["signer_key_id"] == permit["signer_key_id"]:
        raise BootstrapError("trust_purpose_rejected")
    if permit["approval_id"] != approval["approval_id"]:
        raise BootstrapError("permit_approval_mismatch")
    for key in (
        "target_environment", "bank_id", "owner_principal_id", "evidence_payload_sha256",
        "database_identity", "logical_fingerprint", "migration_ids", "code_commit",
        "window_start", "window_end", "allowed_writes",
    ):
        if permit.get(key) != approval.get(key):
            raise BootstrapError("permit_approval_mismatch")
    if manifest["bank_id"] != approval["bank_id"] or manifest["owner_principal_id"] != approval["owner_principal_id"]:
        raise BootstrapError("approval_binding_mismatch")
    if manifest["bank_name"] != approval["bank_name"]:
        raise BootstrapError("approval_binding_mismatch")
    if permit["manifest_sha256"] != hashlib.sha256(manifest_bytes).hexdigest():
        raise BootstrapError("manifest_mismatch")
    if approval["code_commit"] != git_head():
        raise BootstrapError("commit_mismatch")
    _check_lists(approval)
    _window_open(approval, datetime.now(timezone.utc))
    if approval["database_identity"] != _identity_dict(database):
        raise BootstrapError("database_identity_mismatch")
    if file_identity(backup) == file_identity(database):
        raise BootstrapError("backup_refused")
    if file_sha256(backup) != approval["backup_sha256"]:
        raise BootstrapError("backup_mismatch")
    binding = {
        "permit_id": permit["permit_id"],
        "approval_id": approval["approval_id"],
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "database_identity": approval["database_identity"],
    }
    existing = read_consumption(permit["permit_id"])
    if existing is not None:
        _block_existing(existing, binding)
    probe = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if logical_fingerprint(probe) != approval["logical_fingerprint"]:
            raise BootstrapError("fingerprint_mismatch")
        _owner_ready(probe, approval["owner_principal_id"])
    finally:
        probe.close()
    _check_database_preconditions(database, manifest)
    holder = reserve_permit(binding)
    crash_point("after_reserve")
    bound = {
        "database": database,
        "manifest": manifest,
        "approval": approval,
        "permit": permit,
        "manifest_sha256": binding["manifest_sha256"],
        "approval_sha256": hashlib.sha256(approval_path.read_bytes()).hexdigest(),
        "permit_sha256": hashlib.sha256(permit_path.read_bytes()).hexdigest(),
        "manifest_path": manifest_path,
        "approval_path": approval_path,
        "permit_path": permit_path,
    }
    _transition(permit["permit_id"], holder, "EXECUTING")
    now = _now()
    conn = sqlite3.connect(database, timeout=5)
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:
            mark_reconcile(permit["permit_id"])
            raise BootstrapError("database_locked") from exc
        crash_point("after_lock")
        wait_gate("before_recheck")
        try:
            if logical_fingerprint(conn) != approval["logical_fingerprint"]:
                raise BootstrapError("fingerprint_mismatch")
            if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != bound["manifest_sha256"]:
                raise BootstrapError("manifest_mismatch")
            result = _execute_bootstrap(conn, manifest, now)
            detail = {
                "approval_id": approval["approval_id"],
                "permit_id": permit["permit_id"],
                "manifest_sha256": bound["manifest_sha256"],
                "bank_id": approval["bank_id"],
            }
            conn.execute(
                """
                INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
                VALUES (?, ?, 'cbcc_admission_permit', ?, 'consumed', ?, ?)
                """,
                (
                    "aaud_s2perm_" + hashlib.sha256(permit["permit_id"].encode()).hexdigest()[:12],
                    approval["owner_principal_id"],
                    permit["permit_id"],
                    json.dumps(detail, ensure_ascii=False),
                    now,
                ),
            )
            _recheck_files(bound)
            fresh = read_consumption(permit["permit_id"])
            if not fresh or fresh.get("holder") != holder or fresh.get("state") != "EXECUTING":
                raise BootstrapError("reconcile_required")
            conn.commit()
        except BootstrapError:
            conn.rollback()
            mark_reconcile(permit["permit_id"])
            raise
        except sqlite3.Error as exc:
            conn.rollback()
            mark_reconcile(permit["permit_id"])
            raise BootstrapError("bootstrap_failed") from exc
    finally:
        conn.close()
    crash_point("after_commit")
    state = admission_state(database, manifest, permit["permit_id"])
    if not state["complete"]:
        mark_reconcile(permit["permit_id"])
        raise BootstrapError("admission_incomplete")
    _transition(permit["permit_id"], holder, "COMMITTED", {"bank_id": result["bank_id"], "evidence_id": result["evidence_id"]})
    result["action"] = "governed_apply"
    result["permit_id"] = permit["permit_id"]
    result["approval_id"] = approval["approval_id"]
    return result
