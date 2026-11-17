# -*- coding: utf-8 -*-
"""Authorization for 035 then 036. This is not the 037 signer and cannot borrow its permit."""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

DOMAIN = "mnemosyne-035-036-v1"
APPLY_OPERATION = "APPLY_035_036"
ROLLBACK_OPERATION = "ROLLBACK_035_036"
APPLY_STEPS = (
    "035_cross_bank_dependency",
    "036_execution_context_and_cursor",
)
PERMIT_KEYS = {
    "permit_id",
    "operation",
    "git_commit",
    "executor_sha256",
    "expires_at",
    "maintenance_window",
    "target_path",
    "target_identity",
    "backup_path",
    "backup_sha256",
    "backup_identity",
    "schema_expectation",
    "approver_id",
    "executor_id",
    "migrations",
}
IDENTITY_KEYS = {"volume_serial", "file_index", "size", "links", "sha256"}
FOREIGN_MARKERS = ("APPLY_037", "ROLLBACK_037", "037_events_recorded_index")


class AuthorizationError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def canonical(document: dict[str, Any]) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def permit_sha256(permit: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(permit)).hexdigest()


def _parse(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def sign_permit(
    permit: dict[str, Any],
    private_key: Ed25519PrivateKey,
    *,
    authorized_at: str,
    valid_from: str,
    valid_until: str,
) -> dict[str, Any]:
    """Test and ceremony helper. A signature made here is not a production permit."""
    public = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fingerprint = hashlib.sha256(public).hexdigest()
    signed = {
        "domain": DOMAIN,
        "permit_sha256": permit_sha256(permit),
        "permit_id": permit["permit_id"],
        "operation": permit["operation"],
        "approver_id": permit["approver_id"],
        "public_key_fingerprint": fingerprint,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
    }
    return {
        "domain": DOMAIN,
        "permit_id": permit["permit_id"],
        "authorizer": permit["approver_id"],
        "public_key": base64.b64encode(public).decode("ascii"),
        "fingerprint": fingerprint,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "signature": base64.b64encode(private_key.sign(canonical(signed))).decode("ascii"),
    }


def _reject_foreign(permit: dict[str, Any]) -> None:
    operation = str(permit.get("operation") or "")
    if operation in {"APPLY_037", "ROLLBACK_037"} or "037_" in operation:
        raise AuthorizationError("foreign_permit_rejected")
    for item in permit.get("migrations") or []:
        if "037_" in str(item) or str(item) in FOREIGN_MARKERS:
            raise AuthorizationError("foreign_permit_rejected")


def verify_permit(
    permit: dict[str, Any],
    approval: dict[str, Any],
    *,
    observed_commit: str,
    observed_executor_sha256: str,
    executor_id: str,
    target_path: str,
    target_identity: dict[str, Any],
    backup_sha256: str,
    backup_identity: dict[str, Any],
    now: datetime | None = None,
) -> str:
    """Check the permit before any SQLite write connection is opened."""
    if not isinstance(permit, dict) or set(permit.keys()) != PERMIT_KEYS:
        raise AuthorizationError("permit_shape")
    _reject_foreign(permit)
    if permit["operation"] not in {APPLY_OPERATION, ROLLBACK_OPERATION}:
        raise AuthorizationError("operation_rejected")
    if approval.get("domain") != DOMAIN:
        raise AuthorizationError("domain_rejected")
    if "signature" not in approval or "public_key" not in approval:
        raise AuthorizationError("signature_required")
    try:
        public_bytes = base64.b64decode(approval["public_key"], validate=True)
        signature = base64.b64decode(approval["signature"], validate=True)
    except Exception as exc:
        raise AuthorizationError("signature_malformed") from exc
    fingerprint = hashlib.sha256(public_bytes).hexdigest()
    if approval.get("fingerprint") != fingerprint:
        raise AuthorizationError("signer_fingerprint_mismatch")
    moment = now or datetime.now(timezone.utc)
    if moment < _parse(approval["valid_from"]) or moment >= _parse(approval["valid_until"]):
        raise AuthorizationError("signer_expired")
    if moment >= _parse(permit["expires_at"]):
        raise AuthorizationError("permit_expired")
    window = permit["maintenance_window"]
    if not isinstance(window, dict):
        raise AuthorizationError("permit_shape")
    if moment < _parse(window["not_before"]) or moment >= _parse(window["not_after"]):
        raise AuthorizationError("outside_maintenance_window")
    if permit["approver_id"] != approval.get("authorizer"):
        raise AuthorizationError("approver_mismatch")
    if permit["approver_id"] == executor_id or permit["executor_id"] != executor_id:
        raise AuthorizationError("roles_not_separated")
    if permit["git_commit"] != observed_commit:
        raise AuthorizationError("git_commit_mismatch")
    if permit["executor_sha256"] != observed_executor_sha256:
        raise AuthorizationError("executor_hash_mismatch")
    if permit["target_path"] != target_path:
        raise AuthorizationError("target_mismatch")
    if set(permit["target_identity"]) != IDENTITY_KEYS or set(target_identity) != IDENTITY_KEYS:
        raise AuthorizationError("permit_shape")
    if permit["target_identity"] != target_identity:
        raise AuthorizationError("identity_mismatch")
    if permit["backup_sha256"] != backup_sha256:
        raise AuthorizationError("backup_mismatch")
    if permit["backup_identity"] != backup_identity:
        raise AuthorizationError("backup_identity_mismatch")
    if permit["operation"] == APPLY_OPERATION and list(permit["migrations"]) != list(APPLY_STEPS):
        raise AuthorizationError("migration_list_rejected")
    if permit["operation"] == ROLLBACK_OPERATION and permit["migrations"] != []:
        raise AuthorizationError("rollback_does_not_run_sql")
    schema = permit["schema_expectation"]
    if not isinstance(schema, dict):
        raise AuthorizationError("permit_shape")
    if permit["operation"] == APPLY_OPERATION:
        required = {"033_scenario_membership_object_index", "034_tms_home_bank_grant_revision"}
        absent = set(APPLY_STEPS) | {"037_events_recorded_index"}
    else:
        required = set(APPLY_STEPS)
        absent = {"037_events_recorded_index"}
    if set(schema.get("required", [])) != required or set(schema.get("absent", [])) != absent:
        raise AuthorizationError("schema_expectation_rejected")
    digest = permit_sha256(permit)
    signed = {
        "domain": DOMAIN,
        "permit_sha256": digest,
        "permit_id": permit["permit_id"],
        "operation": permit["operation"],
        "approver_id": permit["approver_id"],
        "public_key_fingerprint": fingerprint,
        "authorized_at": approval["authorized_at"],
        "valid_from": approval["valid_from"],
        "valid_until": approval["valid_until"],
    }
    if approval.get("permit_id") != permit["permit_id"]:
        raise AuthorizationError("approval_does_not_bind_permit")
    try:
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical(signed))
    except InvalidSignature as exc:
        raise AuthorizationError("signature_rejected") from exc
    return digest
