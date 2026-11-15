# -*- coding: utf-8 -*-
"""Verify a full 037 authorization, then hand the projected permit to the executor."""
from __future__ import annotations

import hashlib
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cognitive_memory.storage.admitted_037 import (
    PRODUCTION_TRUST_REGISTRY,
    REHEARSAL_PURPOSE,
    execute_admitted_037,
)
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import canonical_permit, permit_sha256
from cognitive_memory.storage.production_guard import LIVE_PATH, ProductionMigrationForbidden
from cognitive_memory.storage.trust_registry import (
    active_anchor,
    anchor_by_revision,
    assert_clock,
    assert_pair,
    load_registry,
    project_executor_trust,
)

OPERATION_FIELDS = {
    "approval_id", "permit_id", "permit_sha256", "git_commit", "operation", "target_path",
    "target_identity", "backup_sha256", "backup_digest", "backup_identity", "migrations",
    "expected_diff", "maintenance_window", "signer_anchor_id", "signer_fingerprint",
    "signer_revision", "signed_at", "expires_at", "legacy_operation",
}
PERMIT_FIELDS = {
    "permit_id", "approval_id", "operation", "git_commit", "target_identity", "backup_identity",
    "backup_sha256", "expected_diff", "maintenance_window", "issued_at", "expires_at",
    "signer_anchor_id", "signer_fingerprint", "signer_revision", "permit",
}


def _ignore_environment() -> None:
    unused = (
        os.environ.get("MNEMOSYNE_GOVERNANCE_MODE"),
        os.environ.get("MNEMOSYNE_ALLOW_LIVE"),
        os.environ.get("MNEMOSYNE_037_EXECUTE"),
        os.environ.get("MNEMOSYNE_TRUST_BYPASS"),
    )
    if unused is None:
        raise ProductionMigrationForbidden("live_production_mode_closed")


def _verify_document(document: dict, role: str, *, now: datetime) -> dict:
    if document.get("role") != role or "decision" in document or document.get("decision") == "approved":
        raise IsolatedMigrationError("signature_required", committed=False)
    if "signature" not in document or "body" not in document or "public_key" not in document:
        raise IsolatedMigrationError("signature_required", committed=False)
    try:
        public = base64_decode(document["public_key"])
        signature = base64_decode(document["signature"])
    except Exception as exc:
        raise IsolatedMigrationError("signature_malformed", committed=False) from exc
    fingerprint = hashlib.sha256(public).hexdigest()
    if document.get("fingerprint") != fingerprint:
        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
    if now < _stamp(document["valid_from"]) or now >= _stamp(document["valid_until"]):
        raise IsolatedMigrationError("signer_expired", committed=False)
    signed = {
        "body_sha256": hashlib.sha256(canonical_permit(document["body"])).hexdigest(),
        "role": role,
        "public_key_fingerprint": fingerprint,
        "authorizer": document["authorizer"],
        "authorized_at": document["authorized_at"],
        "valid_from": document["valid_from"],
        "valid_until": document["valid_until"],
    }
    try:
        Ed25519PublicKey.from_public_bytes(public).verify(signature, canonical_permit(signed))
    except InvalidSignature as exc:
        raise IsolatedMigrationError("signature_rejected", committed=False) from exc
    return document["body"]


def base64_decode(value: str) -> bytes:
    import base64
    return base64.b64decode(value, validate=True)


def _stamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _usable(document: dict, anchor_id: str, revision: int, *, role: str, purpose: str, now: datetime) -> dict:
    record = anchor_by_revision(document, anchor_id, revision)
    current = active_anchor(document, anchor_id, role=role, purpose=purpose, now=now)
    if int(current["revision"]) != int(revision) or record["fingerprint"] != current["fingerprint"]:
        raise IsolatedMigrationError("anchor_revision_mismatch", committed=False)
    if record["lifecycle"] != "ACTIVE" or record["role"] != role or record["purpose"] != purpose:
        raise IsolatedMigrationError("trust_anchor_role_mismatch", committed=False)
    return record


def execute_governed_037(
    db_path: Path,
    operation_document: dict,
    permit_document: dict,
    *,
    registry_path: Path,
    observed_commit: str,
    audit_path: Path,
    ledger_path: Path,
    now: datetime | None = None,
    before_open=None,
    prepare_locked=None,
    after_claim=None,
    after_commit=None,
) -> dict:
    """Check the registry and both full signatures, then call the admitted executor."""
    _ignore_environment()
    if Path(db_path).resolve() == LIVE_PATH.resolve():
        raise ProductionMigrationForbidden("live_production_database")
    if Path(registry_path).resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    moment = now or datetime.now(timezone.utc)
    registry = load_registry(registry_path)
    assert_clock(registry, moment)
    operation = _verify_document(operation_document, "operation_approver", now=moment)
    permit_body = _verify_document(permit_document, "execution_permit", now=moment)
    if set(operation) != OPERATION_FIELDS or set(permit_body) != PERMIT_FIELDS:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    permit = permit_body["permit"]
    if permit_sha256(permit) != operation["permit_sha256"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    if operation["permit_id"] != permit["permit_id"] or permit_body["permit_id"] != permit["permit_id"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    if operation["approval_id"] != permit_body["approval_id"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    if operation["git_commit"] != observed_commit or permit["git_commit"] != observed_commit:
        raise IsolatedMigrationError("git_commit_mismatch", committed=False)
    for key in ("operation", "git_commit", "backup_sha256", "expected_diff", "maintenance_window"):
        if operation[key] != permit_body[key]:
            raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    purpose = REHEARSAL_PURPOSE
    approver = _usable(
        registry, operation["signer_anchor_id"], int(operation["signer_revision"]),
        role="operation_approver", purpose=purpose, now=moment,
    )
    executor = _usable(
        registry, permit_body["signer_anchor_id"], int(permit_body["signer_revision"]),
        role="execution_permit", purpose=purpose, now=moment,
    )
    if approver["fingerprint"] != operation["signer_fingerprint"] or executor["fingerprint"] != permit_body["signer_fingerprint"]:
        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
    if operation_document["fingerprint"] != approver["fingerprint"] or permit_document["fingerprint"] != executor["fingerprint"]:
        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
    if approver["purpose"] != REHEARSAL_PURPOSE or executor["purpose"] != REHEARSAL_PURPOSE:
        raise IsolatedMigrationError("trust_anchor_role_mismatch", committed=False)
    if Path(operation["target_path"]).resolve() != Path(db_path).resolve():
        raise IsolatedMigrationError("target_path_mismatch", committed=False)
    if operation["legacy_operation"]["target_path"] != operation["target_path"]:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    assert_pair(registry, approver, executor)
    projected = project_executor_trust(registry, [approver, executor])
    with tempfile.TemporaryDirectory(dir=Path(registry_path).parent) as temporary:
        trust_path = Path(temporary) / "executor-trust.json"
        trust_path.write_text(__import__("json").dumps(projected), encoding="utf-8")
        result = execute_admitted_037(
            db_path, permit, permit_document["legacy"], operation_document["legacy"],
            trust_path=trust_path, observed_commit=observed_commit, audit_path=audit_path,
            ledger_path=ledger_path, now=moment, before_open=before_open,
            prepare_locked=prepare_locked, after_claim=after_claim, after_commit=after_commit,
        )
    result["approval_id"] = operation["approval_id"]
    result["governance_mode"] = registry["governance_mode"]
    return result


