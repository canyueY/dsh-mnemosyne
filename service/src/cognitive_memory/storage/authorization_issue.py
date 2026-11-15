# -*- coding: utf-8 -*-
"""Sign 037 documents. The executor does not import this module."""
from __future__ import annotations

import base64
import hashlib

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.production_037 import canonical_permit, permit_sha256
from cognitive_memory.storage.production_authorization import sign_operation_approval, sign_permit


def public_parts(key: Ed25519PrivateKey) -> tuple[str, str]:
    raw = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return base64.b64encode(raw).decode("ascii"), hashlib.sha256(raw).hexdigest()


def _signed(body: dict, key: Ed25519PrivateKey, role: str, *, authorizer: str, authorized_at: str, valid_from: str, valid_until: str) -> dict:
    public, fingerprint = public_parts(key)
    digest = hashlib.sha256(canonical_permit(body)).hexdigest()
    signed = {
        "body_sha256": digest,
        "role": role,
        "public_key_fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
    }
    return {
        "body": body,
        "public_key": public,
        "fingerprint": fingerprint,
        "authorizer": authorizer,
        "authorized_at": authorized_at,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "role": role,
        "signature": base64.b64encode(key.sign(canonical_permit(signed))).decode("ascii"),
    }


def issue_operation(body: dict, key: Ed25519PrivateKey, **meta) -> dict:
    if "legacy_operation" not in body or "signer_anchor_id" not in body:
        raise IsolatedMigrationError("approval_binding_mismatch", committed=False)
    document = _signed(body, key, "operation_approver", **meta)
    document["legacy"] = sign_operation_approval(
        body["legacy_operation"], key, authorizer=meta["authorizer"],
        authorized_at=meta["authorized_at"], valid_from=meta["valid_from"], valid_until=meta["valid_until"],
    )
    return document


def build_signed(
    permit: dict,
    *,
    approval_id: str,
    approver_id: str,
    executor_id: str,
    approver_key: Ed25519PrivateKey,
    executor_key: Ed25519PrivateKey,
    expected_diff: dict,
    target_path: str,
    signer_revision: int = 1,
    executor_revision: int | None = None,
    meta: dict,
) -> tuple[dict, dict]:
    """Sign the full approval and the full permit. The caller supplies the keys."""
    identity = {key: permit["target_identity"][key] for key in ("volume_serial", "file_index", "size", "sha256")}
    legacy = {
        "approval_id": approval_id,
        "permit_id": permit["permit_id"],
        "permit_sha256": permit_sha256(permit),
        "git_commit": permit["git_commit"],
        "operation": permit["operation"],
        "expected_diff": expected_diff,
        "maintenance_window": permit["maintenance_window"],
        "target_identity": identity,
        "backup_sha256": permit["backup_sha256"],
        "backup_digest": permit["backup_digest"],
        "backup_identity": permit["backup_identity"],
        "migrations": permit["migrations"],
        "target_path": target_path,
    }
    operation_body = {
        **legacy,
        "signer_anchor_id": approver_id,
        "signer_fingerprint": public_parts(approver_key)[1],
        "signer_revision": signer_revision,
        "signed_at": meta["authorized_at"],
        "expires_at": meta["valid_until"],
        "legacy_operation": legacy,
    }
    permit_body = {
        "permit_id": permit["permit_id"],
        "approval_id": approval_id,
        "operation": permit["operation"],
        "git_commit": permit["git_commit"],
        "target_identity": identity,
        "backup_identity": permit["backup_identity"],
        "backup_sha256": permit["backup_sha256"],
        "expected_diff": expected_diff,
        "maintenance_window": permit["maintenance_window"],
        "issued_at": meta["authorized_at"],
        "expires_at": meta["valid_until"],
        "signer_anchor_id": executor_id,
        "signer_fingerprint": public_parts(executor_key)[1],
        "signer_revision": signer_revision if executor_revision is None else executor_revision,
        "permit": permit,
    }
    return issue_operation(operation_body, approver_key, **meta), issue_permit(permit_body, executor_key, **meta)


def issue_permit(body: dict, key: Ed25519PrivateKey, **meta) -> dict:
    document = _signed(body, key, "execution_permit", **meta)
    document["legacy"] = sign_permit(
        body["permit"], key, authorizer=meta["authorizer"],
        authorized_at=meta["authorized_at"], valid_from=meta["valid_from"], valid_until=meta["valid_until"],
    )
    return document
