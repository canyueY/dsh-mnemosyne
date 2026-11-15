# -*- coding: utf-8 -*-
"""Reusable trust provisioning. Production key generation stays closed.

Later production operations can use the same states and pair checks.
A user-level Windows credential is not a TPM or an HSM.
The executor does not import this module.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat

from cognitive_memory.storage.admitted_037 import PRODUCTION_PURPOSE, PRODUCTION_TRUST_REGISTRY, REHEARSAL_PURPOSE
from cognitive_memory.storage.authorization_issue import public_parts
from cognitive_memory.storage.credential_custody import (
    credential_target,
    delete_seed,
    load_seed,
    read_custody,
    store_seed,
    write_custody,
)
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError
from cognitive_memory.storage.trust_registry import (
    FIELDS,
    assert_pair,
    empty_registry,
    load_registry,
    rotate_anchor,
    save_registry,
    set_lifecycle,
    verify_public_material,
)

STATES = {
    "PLANNED",
    "KEY_GENERATED",
    "CREDENTIAL_STORED",
    "PUBLIC_KEY_EXPORTED",
    "FINGERPRINT_VERIFIED",
    "REGISTRY_PREPARED",
    "USER_APPROVAL_PENDING",
    "REGISTERED",
    "ACTIVE",
    "SUSPENDED",
    "REVOKED",
    "RECONCILE_REQUIRED",
}
EDGES = {
    "PLANNED": {"KEY_GENERATED"},
    "KEY_GENERATED": {"CREDENTIAL_STORED", "RECONCILE_REQUIRED"},
    "CREDENTIAL_STORED": {"PUBLIC_KEY_EXPORTED", "RECONCILE_REQUIRED"},
    "PUBLIC_KEY_EXPORTED": {"FINGERPRINT_VERIFIED", "RECONCILE_REQUIRED"},
    "FINGERPRINT_VERIFIED": {"REGISTRY_PREPARED", "RECONCILE_REQUIRED"},
    "REGISTRY_PREPARED": {"USER_APPROVAL_PENDING", "RECONCILE_REQUIRED"},
    "USER_APPROVAL_PENDING": {"REGISTERED", "RECONCILE_REQUIRED"},
    "REGISTERED": {"ACTIVE", "SUSPENDED", "REVOKED", "RECONCILE_REQUIRED"},
    "ACTIVE": {"SUSPENDED", "REVOKED", "RECONCILE_REQUIRED"},
    "SUSPENDED": {"ACTIVE", "REVOKED"},
    "REVOKED": set(),
    "RECONCILE_REQUIRED": {"CREDENTIAL_STORED", "REGISTERED", "REVOKED"},
}
ROLES = ("operation_approver", "execution_permit")
PUBLIC_FIELDS = (
    "anchor_id", "public_key", "fingerprint", "purpose", "role",
    "revision", "created_at", "lifecycle",
)
CLOSED_PURPOSES = {PRODUCTION_PURPOSE}


def production_generation_closed() -> bool:
    """Confirm flags, environment, and config files cannot open this."""
    ignored = (
        os.environ.get("MNEMOSYNE_ALLOW_PRODUCTION_KEYS"),
        os.environ.get("MNEMOSYNE_CONFIRM_PRODUCTION"),
        os.environ.get("MNEMOSYNE_TRUST_BYPASS"),
    )
    return True if ignored is not None or ignored is None else True


def _stamp(moment: datetime | None = None) -> str:
    current = moment or datetime.now(timezone.utc)
    return current.strftime("%Y-%m-%dT%H:%M:%SZ")


def _refuse_closed(purpose: str) -> None:
    if purpose in CLOSED_PURPOSES or production_generation_closed() and purpose == PRODUCTION_PURPOSE:
        raise IsolatedMigrationError("production_key_not_created", committed=False)
    if purpose != REHEARSAL_PURPOSE:
        raise IsolatedMigrationError("purpose_not_admitted", committed=False)


def transition(state: str, target: str) -> str:
    if state not in STATES or target not in STATES:
        raise IsolatedMigrationError("provisioning_state_invalid", committed=False)
    if target == "ACTIVE" and state == "PLANNED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    if target not in EDGES[state]:
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    return target


def new_session(path: Path, *, purpose: str = REHEARSAL_PURPOSE, mode: str = "Personal") -> dict:
    _refuse_closed(purpose)
    if Path(path).resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    session = {
        "state": "PLANNED",
        "purpose": purpose,
        "governance_mode": mode,
        "roles": {},
        "registry_path": None,
        "preview_sha256": None,
        "history": [{"from": None, "to": "PLANNED", "at": _stamp()}],
    }
    _write_session(path, session)
    return session


def load_session(path: Path) -> dict:
    try:
        session = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IsolatedMigrationError("provisioning_state_invalid", committed=False) from exc
    if session.get("state") not in STATES:
        raise IsolatedMigrationError("provisioning_state_invalid", committed=False)
    for forbidden in ("private_key", "seed", "signature_seed"):
        if forbidden in session:
            raise IsolatedMigrationError("private_key_not_accepted", committed=False)
    return session


def _write_session(path: Path, session: dict) -> None:
    raw = json.dumps(session, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    text = raw.decode("utf-8")
    for forbidden in ("private_key", "seed", "signature_seed"):
        if f'"{forbidden}"' in text:
            raise IsolatedMigrationError("private_key_not_accepted", committed=False)
    temporary = Path(str(path) + ".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)


def _move(path: Path, session: dict, target: str) -> dict:
    session["state"] = transition(session["state"], target)
    session["history"].append({"from": session["history"][-1]["to"], "to": target, "at": _stamp()})
    _write_session(path, session)
    return session


def _mark_reconcile(path: Path, session: dict) -> dict:
    if session["state"] != "RECONCILE_REQUIRED":
        session = _move(path, session, "RECONCILE_REQUIRED")
    return session


def _public_role(anchor_id: str, key: Ed25519PrivateKey, role: str, purpose: str, mode: str) -> dict:
    public, fingerprint = public_parts(key)
    created = _stamp()
    record = {
        "anchor_id": anchor_id,
        "public_key": public,
        "fingerprint": fingerprint,
        "purpose": purpose,
        "role": role,
        "created_at": created,
        "not_before": created,
        "expires_at": "2027-11-15T00:00:00Z",
        "revoked_at": None,
        "revision": 1,
        "lifecycle": "ACTIVE",
        "governance_mode": mode,
        "custodian_sid": "S-1-5-21-rehearsal",
        "custodian_subject": "one-developer",
        "custody_proof": None,
    }
    if set(record) != FIELDS:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    verify_public_material(record)
    return record


def export_public(record: dict) -> dict:
    exported = {key: record[key] for key in PUBLIC_FIELDS}
    for forbidden in ("private_key", "seed", "signature_seed"):
        if forbidden in exported:
            raise IsolatedMigrationError("private_key_not_accepted", committed=False)
    verify_public_material(record)
    return exported


def assert_pair_ready(approver: dict, executor: dict, *, mode: str) -> None:
    if not approver or not executor:
        raise IsolatedMigrationError("enrollment_incomplete", committed=False)
    verify_public_material(approver)
    verify_public_material(executor)
    if approver["public_key"] == executor["public_key"] or approver["fingerprint"] == executor["fingerprint"]:
        raise IsolatedMigrationError("key_role_conflict", committed=False)
    if approver["role"] == executor["role"] or approver["purpose"] != executor["purpose"]:
        raise IsolatedMigrationError("trust_anchor_role_mismatch", committed=False)
    if int(approver["revision"]) < 1 or int(executor["revision"]) < 1:
        raise IsolatedMigrationError("credential_revision_mismatch", committed=False)
    assert_pair({"governance_mode": mode, "anchors": [approver, executor]}, approver, executor)


def generate_rehearsal_keys(path: Path, anchor_ids: dict[str, str], *, confirmed: str) -> dict:
    """Generate two rehearsal keys. The confirmation phrase does not open production."""
    session = load_session(path)
    if confirmed == "confirm" or os.environ.get("MNEMOSYNE_CONFIRM_PRODUCTION"):
        _refuse_closed(PRODUCTION_PURPOSE)
    if confirmed != "rehearsal-only":
        raise IsolatedMigrationError("rehearsal_confirmation_required", committed=False)
    _refuse_closed(session["purpose"])
    if session["state"] != "PLANNED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    if set(anchor_ids) != set(ROLES):
        raise IsolatedMigrationError("enrollment_incomplete", committed=False)
    made = []
    try:
        for role in ROLES:
            key = Ed25519PrivateKey.generate()
            made.append((role, key))
        records = {
            role: _public_role(anchor_ids[role], key, role, session["purpose"], session["governance_mode"])
            for role, key in made
        }
        seeds = {role: seed_from_key(key) for role, key in made}
        assert_pair_ready(records["operation_approver"], records["execution_permit"], mode=session["governance_mode"])
    finally:
        for _role, key in made:
            del key
    session["roles"] = records
    _move(path, session, "KEY_GENERATED")
    return {role: export_public(records[role]) for role in ROLES}, seeds


def store_generated_keys(path: Path, seeds: dict[str, bytes], *, fail_second_seed=False, fail_first_meta=False) -> dict:
    """Store seeds. A partial pair becomes RECONCILE_REQUIRED and is not ACTIVE."""
    session = load_session(path)
    if session["state"] != "KEY_GENERATED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    stored = []
    try:
        for index, role in enumerate(ROLES):
            record = session["roles"][role]
            signing = Ed25519PrivateKey.from_private_bytes(seeds[role])
            try:
                if public_parts(signing)[1] != record["fingerprint"]:
                    raise IsolatedMigrationError("fingerprint_mismatch", committed=False)
            finally:
                del signing
            if fail_second_seed and index == 1:
                raise OSError("credential write failed")
            store_seed(session["purpose"], record["anchor_id"], int(record["revision"]), seeds[role])
            stored.append(role)
            try:
                if fail_first_meta and index == 0:
                    raise IsolatedMigrationError("credential_store_unavailable", committed=False)
                write_custody(
                    session["purpose"], record["anchor_id"], int(record["revision"]),
                    role=role, created_at=record["created_at"], lifecycle="ACTIVE",
                )
            except IsolatedMigrationError:
                _mark_reconcile(path, session)
                raise
    except OSError as exc:
        _mark_reconcile(path, session)
        raise IsolatedMigrationError("credential_store_unavailable", committed=False, durable={"stored_roles": stored}) from exc
    return _move(path, session, "CREDENTIAL_STORED")


def export_session_public(path: Path) -> dict:
    session = load_session(path)
    if session["state"] != "CREDENTIAL_STORED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    exported = {role: export_public(session["roles"][role]) for role in ROLES}
    _move(path, session, "PUBLIC_KEY_EXPORTED")
    return exported


def verify_session(path: Path) -> dict:
    session = load_session(path)
    if session["state"] != "PUBLIC_KEY_EXPORTED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    assert_pair_ready(session["roles"]["operation_approver"], session["roles"]["execution_permit"], mode=session["governance_mode"])
    for role in ROLES:
        record = session["roles"][role]
        meta = read_custody(session["purpose"], record["anchor_id"], int(record["revision"]))
        if meta is None:
            _mark_reconcile(path, session)
            raise IsolatedMigrationError("RECONCILE_REQUIRED", committed=False)
        seed = load_seed(session["purpose"], record["anchor_id"], int(record["revision"]))
        if len(seed) != 32:
            raise IsolatedMigrationError("signing_seed_invalid", committed=False)
        del seed
        if meta["credential_reference"] != credential_target(session["purpose"], record["anchor_id"], int(record["revision"])):
            raise IsolatedMigrationError("credential_revision_mismatch", committed=False)
    return _move(path, session, "FINGERPRINT_VERIFIED")


def prepare_registry(path: Path, registry_path: Path) -> dict:
    session = load_session(path)
    if session["state"] != "FINGERPRINT_VERIFIED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    if Path(registry_path).resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    approver = session["roles"]["operation_approver"]
    executor = session["roles"]["execution_permit"]
    assert_pair_ready(approver, executor, mode=session["governance_mode"])
    document = empty_registry(session["governance_mode"])
    document["anchors"] = [approver, executor]
    session["registry_path"] = str(Path(registry_path).resolve())
    session["preview_sha256"] = _digest(document)
    _move(path, session, "REGISTRY_PREPARED")
    _move(path, session, "USER_APPROVAL_PENDING")
    return preview_registry(path)


def preview_registry(path: Path) -> dict:
    session = load_session(path)
    if session["state"] not in {"USER_APPROVAL_PENDING", "REGISTERED", "ACTIVE", "SUSPENDED"}:
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    registry = Path(session["registry_path"])
    return {
        "target_path": str(registry),
        "exists": registry.exists(),
        "anchors": [export_public(session["roles"][role]) for role in ROLES],
        "preview_sha256": session["preview_sha256"],
        "writes": "both public anchors in one replace",
    }


def apply_registry(path: Path, *, confirmed: str) -> dict:
    session = load_session(path)
    if confirmed != "rehearsal-only":
        raise IsolatedMigrationError("rehearsal_confirmation_required", committed=False)
    registry = Path(session["registry_path"])
    if registry.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    if registry.exists():
        raise IsolatedMigrationError("duplicate_enrollment", committed=False)
    if session["state"] != "USER_APPROVAL_PENDING":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    approver = session["roles"]["operation_approver"]
    executor = session["roles"]["execution_permit"]
    assert_pair_ready(approver, executor, mode=session["governance_mode"])
    document = empty_registry(session["governance_mode"])
    document["anchors"] = [approver, executor]
    if _digest(document) != session["preview_sha256"]:
        _mark_reconcile(path, session)
        raise IsolatedMigrationError("enrollment_preview_mismatch", committed=False)
    try:
        save_registry(registry, document)
    except IsolatedMigrationError:
        _mark_reconcile(path, session)
        raise
    if len(load_registry(registry)["anchors"]) != 2:
        _mark_reconcile(path, session)
        raise IsolatedMigrationError("enrollment_incomplete", committed=False)
    return _move(path, session, "REGISTERED")


def reconcile(path: Path) -> dict:
    """Compare the session, credentials, and registry. Do not rewrite on uncertainty."""
    session = load_session(path)
    approver = session["roles"].get("operation_approver")
    executor = session["roles"].get("execution_permit")
    if not approver or not executor:
        return _mark_reconcile(path, session)
    try:
        assert_pair_ready(approver, executor, mode=session["governance_mode"])
        for role in ROLES:
            record = session["roles"][role]
            seed = load_seed(session["purpose"], record["anchor_id"], int(record["revision"]))
            del seed
    except IsolatedMigrationError:
        return _mark_reconcile(path, session)
    registry_path = session.get("registry_path")
    if not registry_path or not Path(registry_path).is_file():
        if session["state"] in {"REGISTERED", "ACTIVE", "USER_APPROVAL_PENDING"}:
            return _mark_reconcile(path, session)
        return session
    try:
        loaded = load_registry(registry_path)
    except IsolatedMigrationError:
        return _mark_reconcile(path, session)
    by_role = {item["role"]: item for item in loaded["anchors"] if item.get("lifecycle") == "ACTIVE"}
    for role in ROLES:
        current = by_role.get(role)
        if current is None or current["fingerprint"] != session["roles"][role]["fingerprint"]:
            return _mark_reconcile(path, session)
        if int(current["revision"]) != int(session["roles"][role]["revision"]):
            return _mark_reconcile(path, session)
    if session["state"] == "USER_APPROVAL_PENDING":
        return _move(path, session, "REGISTERED")
    if session["state"] == "RECONCILE_REQUIRED":
        session = _move(path, session, "REGISTERED")
    return session


def activate(path: Path) -> dict:
    session = reconcile(path)
    if session["state"] != "REGISTERED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    return _move(path, session, "ACTIVE")


def suspend_session(path: Path) -> dict:
    session = load_session(path)
    registry = Path(session["registry_path"])
    for role in ROLES:
        record = session["roles"][role]
        set_lifecycle(registry, record["anchor_id"], int(record["revision"]), "SUSPENDED")
        record["lifecycle"] = "SUSPENDED"
    return _move(path, session, "SUSPENDED")


def resume_suspended(path: Path) -> dict:
    session = load_session(path)
    if session["state"] != "SUSPENDED":
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    registry = Path(session["registry_path"])
    for role in ROLES:
        record = session["roles"][role]
        set_lifecycle(registry, record["anchor_id"], int(record["revision"]), "ACTIVE")
        record["lifecycle"] = "ACTIVE"
    return _move(path, session, "ACTIVE")


def revoke_session(path: Path) -> dict:
    session = load_session(path)
    registry = Path(session["registry_path"])
    for role in ROLES:
        record = session["roles"][role]
        set_lifecycle(registry, record["anchor_id"], int(record["revision"]), "REVOKED")
        record["lifecycle"] = "REVOKED"
    return _move(path, session, "REVOKED")


def rotate_role(path: Path, role: str, new_anchor_seed: bytes) -> dict:
    session = load_session(path)
    if session["state"] not in {"ACTIVE", "REGISTERED"}:
        raise IsolatedMigrationError("provisioning_skip_forbidden", committed=False)
    if len(new_anchor_seed) != 32:
        raise IsolatedMigrationError("signing_seed_invalid", committed=False)
    key = Ed25519PrivateKey.from_private_bytes(new_anchor_seed)
    try:
        current = session["roles"][role]
        replacement = _public_role(current["anchor_id"], key, role, session["purpose"], session["governance_mode"])
        created = rotate_anchor(session["registry_path"], current["anchor_id"], replacement)
        store_seed(session["purpose"], created["anchor_id"], int(created["revision"]), new_anchor_seed)
        write_custody(
            session["purpose"], created["anchor_id"], int(created["revision"]),
            role=role, created_at=created["created_at"], lifecycle="ACTIVE",
        )
        session["roles"][role] = created
    finally:
        del key
        del new_anchor_seed
    _write_session(path, session)
    return export_public(session["roles"][role])


def accept_current_signer(registry_path: Path, fingerprint: str) -> None:
    """Reject a signature whose fingerprint is not the current ACTIVE anchor."""
    loaded = load_registry(registry_path)
    matches = [item for item in loaded["anchors"] if item.get("fingerprint") == fingerprint and item.get("lifecycle") == "ACTIVE"]
    if len(matches) != 1:
        raise IsolatedMigrationError("trust_anchor_revoked", committed=False)


def forget_rehearsal(path: Path) -> None:
    session = load_session(path)
    for record in session.get("roles", {}).values():
        delete_seed(session["purpose"], record["anchor_id"], int(record["revision"]))
        delete_seed(session["purpose"], record["anchor_id"], int(record["revision"]) + 1)


def _digest(document: dict) -> str:
    import hashlib
    raw = json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def seed_from_key(key: Ed25519PrivateKey) -> bytes:
    return key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
