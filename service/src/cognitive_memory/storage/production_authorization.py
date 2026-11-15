# -*- coding: utf-8 -*-
"""Ed25519 authorization for 037. A JSON decision field is not authorization.

This does not use the CBCC lab trust registry. Those anchors expire, and that
registry refuses production credential names.
"""
from __future__ import annotations

import base64
import hashlib
from datetime import datetime, timezone

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import canonical_permit, permit_sha256


def _parse(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def sign_permit(
    permit: dict,
    private_key: Ed25519PrivateKey,
    *,
    authorizer: str,
    authorized_at: str,
    valid_from: str,
    valid_until: str,
) -> dict:
    public = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fingerprint = hashlib.sha256(public).hexdigest()
    signed = {
        "permit_sha256": permit_sha256(permit),
        "permit_id": permit["permit_id"],
        "public_key_fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
    }
    payload = canonical_permit(signed)
    return {
        "permit_id": permit["permit_id"],
        "public_key": base64.b64encode(public).decode("ascii"),
        "fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "signature": base64.b64encode(private_key.sign(payload)).decode("ascii"),
    }


def sign_operation_approval(
    body: dict,
    private_key: Ed25519PrivateKey,
    *,
    authorizer: str,
    authorized_at: str,
    valid_from: str,
    valid_until: str,
) -> dict:
    """Sign the operation decision. This is not the one-time execution permit."""
    public = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    fingerprint = hashlib.sha256(public).hexdigest()
    approval_sha = hashlib.sha256(canonical_permit(body)).hexdigest()
    signed = {
        "approval_sha256": approval_sha,
        "approval_id": body["approval_id"],
        "permit_id": body["permit_id"],
        "public_key_fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "role": "operation_approver",
    }
    return {
        "body": body,
        "public_key": base64.b64encode(public).decode("ascii"),
        "fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "role": "operation_approver",
        "signature": base64.b64encode(private_key.sign(canonical_permit(signed))).decode("ascii"),
    }


def verify_operation_approval(document: dict, *, now: datetime | None = None) -> dict:
    if document.get("role") != "operation_approver":
        raise IsolatedMigrationError("operation_role_mismatch", committed=False)
    if "signature" not in document or "public_key" not in document or "body" not in document:
        raise IsolatedMigrationError("signature_required", committed=False)
    try:
        public_bytes = base64.b64decode(document["public_key"], validate=True)
        signature = base64.b64decode(document["signature"], validate=True)
    except Exception as exc:
        raise IsolatedMigrationError("signature_malformed", committed=False) from exc
    fingerprint = hashlib.sha256(public_bytes).hexdigest()
    if document.get("fingerprint") != fingerprint:
        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
    moment = now or datetime.now(timezone.utc)
    if moment < _parse(document["valid_from"]) or moment >= _parse(document["valid_until"]):
        raise IsolatedMigrationError("signer_expired", committed=False)
    body = document["body"]
    signed = {
        "approval_sha256": hashlib.sha256(canonical_permit(body)).hexdigest(),
        "approval_id": body["approval_id"],
        "permit_id": body["permit_id"],
        "public_key_fingerprint": fingerprint,
        "authorizer": document["authorizer"],
        "authorized_at": document["authorized_at"],
        "valid_from": document["valid_from"],
        "valid_until": document["valid_until"],
        "role": "operation_approver",
    }
    try:
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical_permit(signed))
    except InvalidSignature as exc:
        raise IsolatedMigrationError("signature_rejected", committed=False) from exc
    return body


def verify_signature(permit: dict, approval: dict, *, now: datetime | None = None) -> str:
    if "anchor_id" in approval or str(approval.get("source", "")) == "cbcc":
        raise IsolatedMigrationError("cbcc_anchor_not_accepted_for_037", committed=False)
    if "signature" not in approval or "public_key" not in approval:
        raise IsolatedMigrationError("signature_required", committed=False)
    try:
        public_bytes = base64.b64decode(approval["public_key"], validate=True)
        signature = base64.b64decode(approval["signature"], validate=True)
    except Exception as exc:
        raise IsolatedMigrationError("signature_malformed", committed=False) from exc
    fingerprint = hashlib.sha256(public_bytes).hexdigest()
    if approval.get("fingerprint") != fingerprint:
        raise IsolatedMigrationError("signer_fingerprint_mismatch", committed=False)
    moment = now or datetime.now(timezone.utc)
    if moment < _parse(approval["valid_from"]) or moment >= _parse(approval["valid_until"]):
        raise IsolatedMigrationError("signer_expired", committed=False)
    digest = permit_sha256(permit)
    signed = {
        "permit_sha256": digest,
        "permit_id": permit["permit_id"],
        "public_key_fingerprint": fingerprint,
        "authorizer": approval["authorizer"],
        "authorized_at": approval["authorized_at"],
        "valid_from": approval["valid_from"],
        "valid_until": approval["valid_until"],
    }
    if approval.get("permit_id") != permit["permit_id"]:
        raise IsolatedMigrationError("approval_does_not_bind_permit", committed=False)
    try:
        Ed25519PublicKey.from_public_bytes(public_bytes).verify(signature, canonical_permit(signed))
    except InvalidSignature as exc:
        raise IsolatedMigrationError("signature_rejected", committed=False) from exc
    return digest
