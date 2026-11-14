# -*- coding: utf-8 -*-
"""Governance modes, policy floor, and a recovery ledger outside SQLite and the credential vault.

Personal allows one person to sign both documents with two purpose-specific keys.
Enterprise refuses unless the custody domain is an attested OS account. Declaring
two prefixes in the same Windows credential vault is not that proof.

The recovery ledger is a third local file. Restoring the database and the
credential record does not restore it. An operator who can also roll back that
file is outside this control.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from cognitive_memory.bootstrap_bank import BootstrapError
from cognitive_memory.cbcc_admission import canonical
from cognitive_memory.cbcc_trust import load_registry, read_consumption
from cognitive_memory.identity.grant_cache import invalidate_grant_cache
from cognitive_memory.identity.grants import BLOCKING_LIFECYCLES

FLOOR = {
    "distinct_key_purpose": True,
    "signatures_required": True,
    "permit_single_use": True,
    "executor_can_sign": False,
    "executor_can_register_anchor": False,
    "owner_least_privilege": True,
    "audit_required": True,
}
V2_FIELDS = {
    "schema_version",
    "kind",
    "governance_mode",
    "policy_revision",
    "issuer_principal_id",
    "issuer_role",
    "key_id",
    "key_purpose",
    "approval_id",
    "permit_id",
    "target_bank_id",
    "owner_principal_id",
    "manifest_hash",
    "database_identity",
    "database_fingerprint",
    "expected_changes",
    "valid_from",
    "expires_at",
    "operation_scope",
    "signer_key_id",
    "target_environment",
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def default_policy(mode: str) -> dict[str, Any]:
    if mode not in {"personal", "team", "enterprise"}:
        raise BootstrapError("governance_mode_rejected")
    independent = mode == "enterprise"
    threshold = 2 if mode == "enterprise" else 1
    return {
        "approval_governance_mode": mode,
        "policy_revision": 1,
        "approval": {
            "require_independent_signer": independent,
            "require_distinct_key": True,
            "require_os_custody": independent,
            "threshold": threshold,
            "total_signers": 3 if mode == "enterprise" else 1,
        },
        "permit": {
            "require_independent_signer": independent,
            "require_distinct_key": True,
            "require_os_custody": independent,
            "single_use": True,
        },
        "executor": {"can_sign": False, "can_register_anchor": False},
        "auditor": {"read_only": True},
    }


def _floor_ok(policy: dict[str, Any]) -> None:
    if policy.get("approval", {}).get("require_distinct_key") is not True:
        raise BootstrapError("governance_floor_rejected")
    if policy.get("permit", {}).get("require_distinct_key") is not True:
        raise BootstrapError("governance_floor_rejected")
    if policy.get("permit", {}).get("single_use") is not True:
        raise BootstrapError("governance_floor_rejected")
    if policy.get("executor", {}).get("can_sign") is not False:
        raise BootstrapError("governance_floor_rejected")
    if policy.get("executor", {}).get("can_register_anchor") is not False:
        raise BootstrapError("governance_floor_rejected")


def verify_policy_document(document: dict[str, Any], registry_path: Path) -> dict[str, Any]:
    """A raw policy file is not authorization. The payload must be signed."""
    payload = document.get("payload") if isinstance(document, dict) else None
    signature = document.get("signature") if isinstance(document, dict) else None
    if not isinstance(payload, dict) or not isinstance(signature, dict):
        raise BootstrapError("policy_unsigned")
    _floor_ok(payload)
    mode = payload.get("approval_governance_mode")
    if mode not in {"personal", "team", "enterprise"}:
        raise BootstrapError("governance_mode_rejected")
    registry = load_registry(registry_path)
    anchor_id = str(payload.get("signer_key_id") or "")
    anchor = next((item for item in registry["anchors"] if item.get("anchor_id") == anchor_id), None)
    if anchor is None or anchor.get("revoked_at") or anchor.get("purpose") != "operation_approval":
        raise BootstrapError("trust_unregistered")
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor["public_key_hex"]))
        key.verify(bytes.fromhex(signature.get("value", "")), canonical(payload).encode("utf-8"))
    except (InvalidSignature, ValueError) as exc:
        raise BootstrapError("policy_unsigned") from exc
    return payload


def merge_policy(base: dict[str, Any], lower: dict[str, Any]) -> dict[str, Any]:
    """Lower layers cannot weaken the floor or an already stricter mode."""
    merged = json.loads(json.dumps(base))
    rank = {"personal": 1, "team": 2, "enterprise": 3}
    if rank[lower["approval_governance_mode"]] < rank[base["approval_governance_mode"]]:
        raise BootstrapError("governance_downgrade_rejected")
    for section in ("approval", "permit"):
        for key, value in lower.get(section, {}).items():
            current = merged[section].get(key)
            if key.startswith("require_") and current is True and value is False:
                raise BootstrapError("governance_floor_rejected")
            if key == "threshold" and isinstance(current, int) and int(value) < current:
                raise BootstrapError("governance_floor_rejected")
            if key == "single_use" and current is True and value is False:
                raise BootstrapError("governance_floor_rejected")
    return merged


def request_downgrade(current: dict[str, Any], proposed: dict[str, Any], *, open_permits: list[dict[str, Any]], approver_role: str) -> dict[str, Any]:
    rank = {"personal": 1, "team": 2, "enterprise": 3}
    if rank[proposed["approval_governance_mode"]] >= rank[current["approval_governance_mode"]]:
        raise BootstrapError("governance_downgrade_rejected")
    if approver_role != "governance_admin":
        raise BootstrapError("governance_downgrade_rejected")
    pending = [item for item in open_permits if item.get("state") in {"RESERVED", "EXECUTING", "RECONCILE_REQUIRED", "ISSUED"}]
    if pending:
        raise BootstrapError("governance_downgrade_rejected")
    _floor_ok(proposed)
    out = json.loads(json.dumps(proposed))
    out["policy_revision"] = int(current["policy_revision"]) + 1
    out["downgrade_from"] = current["approval_governance_mode"]
    out["downgrade_reason_recorded"] = True
    return out


def verify_v2(document: dict[str, Any], registry_path: Path) -> dict[str, Any]:
    payload = document.get("payload") if isinstance(document, dict) else None
    signature = document.get("signature") if isinstance(document, dict) else None
    if not isinstance(payload, dict) or payload.get("schema_version") != 2 or set(payload) != V2_FIELDS:
        raise BootstrapError("governance_document_rejected")
    if not isinstance(signature, dict):
        raise BootstrapError("signature_invalid")
    registry = load_registry(registry_path)
    anchor = next((item for item in registry["anchors"] if item.get("anchor_id") == payload.get("signer_key_id")), None)
    if anchor is None:
        raise BootstrapError("trust_unregistered")
    if anchor.get("revoked_at"):
        raise BootstrapError("trust_revoked")
    if anchor.get("purpose") != payload.get("key_purpose"):
        raise BootstrapError("trust_purpose_rejected")
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(anchor["public_key_hex"]))
        key.verify(bytes.fromhex(signature.get("value", "")), canonical(payload).encode("utf-8"))
    except (InvalidSignature, ValueError) as exc:
        raise BootstrapError("signature_invalid") from exc
    payload = dict(payload)
    payload["_custody_domain"] = anchor.get("custody_domain")
    payload["_custody_attestation"] = anchor.get("custody_attestation")
    return payload


def evaluate_trust_operation(
    *,
    policy: dict[str, Any],
    approvals: list[dict[str, Any]],
    permit: dict[str, Any],
) -> dict[str, str]:
    """ALLOW, DENY, BLOCKED, or RECONCILE_REQUIRED. Reason codes stay internal."""
    try:
        _floor_ok(policy)
        mode = policy["approval_governance_mode"]
        if permit.get("governance_mode") != mode or int(permit.get("policy_revision") or 0) != int(policy["policy_revision"]):
            return {"decision": "DENY", "reason": "policy_revision_mismatch"}
        if permit.get("key_purpose") != "execution_permit":
            return {"decision": "DENY", "reason": "trust_purpose_rejected"}
        for item in approvals:
            if item.get("key_purpose") != "operation_approval":
                return {"decision": "DENY", "reason": "trust_purpose_rejected"}
            if item.get("key_id") == permit.get("key_id"):
                return {"decision": "DENY", "reason": "key_reused"}
        if mode == "enterprise" and any(item.get("issuer_principal_id") == permit.get("issuer_principal_id") for item in approvals):
            return {"decision": "DENY", "reason": "enterprise_same_principal"}
        signers = []
        seen = set()
        for item in approvals:
            ident = item.get("issuer_principal_id")
            if ident in seen:
                continue
            seen.add(ident)
            signers.append(item)
        need = int(policy["approval"]["threshold"])
        if len(signers) < need:
            return {"decision": "DENY", "reason": "threshold_not_met"}
        if mode == "personal":
            return {"decision": "ALLOW", "reason": "personal_distinct_keys"}
        if mode == "team":
            if policy["approval"].get("require_independent_signer") and len({item["issuer_principal_id"] for item in signers}) < need:
                return {"decision": "DENY", "reason": "threshold_not_met"}
            return {"decision": "ALLOW", "reason": "team_threshold_met"}
        if len({item.get("issuer_principal_id") for item in signers}) < need:
            return {"decision": "DENY", "reason": "threshold_not_met"}
        domains = {item.get("_custody_domain") for item in signers} | {permit.get("_custody_domain")}
        attestations = {item.get("_custody_attestation") for item in signers} | {permit.get("_custody_attestation")}
        if len(domains) < 2 or "os_account" not in attestations or attestations != {"os_account"}:
            return {"decision": "BLOCKED", "reason": "custody_unproven"}
        return {"decision": "ALLOW", "reason": "enterprise_threshold_met"}
    except BootstrapError as exc:
        return {"decision": "DENY", "reason": exc.code}


def ledger_path() -> Path:
    raw = os.environ.get("CBCC_S2_RECOVERY_LEDGER", r"C:\Users\残月Y\AppData\Local\Mnemosyne-CBCC-Recovery\consumption.jsonl")
    path = Path(raw)
    if "Mnemosyne Memory Bank" in str(path) or "production-backup" in str(path):
        raise BootstrapError("recovery_ledger_refused")
    return path


def append_ledger(record: dict[str, Any]) -> None:
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, sort_keys=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def latest_ledger(permit_id: str) -> dict[str, Any] | None:
    path = ledger_path()
    if not path.is_file():
        return None
    found = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if item.get("permit_id") == permit_id:
            found = item
    return found


def recovery_decision(permit_id: str, *, sqlite_consumed: bool) -> dict[str, str]:
    """Any committed domain blocks replay. Disagreement is reconciliation, not a retry."""
    credential = read_consumption(permit_id)
    ledger = latest_ledger(permit_id)
    states = {
        "sqlite": "COMMITTED" if sqlite_consumed else "ABSENT",
        "credential": (credential or {}).get("state") or "ABSENT",
        "ledger": (ledger or {}).get("state") or "ABSENT",
    }
    incomplete = {"RESERVED", "EXECUTING", "RECONCILE_REQUIRED"}
    if incomplete & set(states.values()):
        return {"decision": "RECONCILE_REQUIRED", "reason": "recovery_incomplete", **states}
    if "COMMITTED" in states.values():
        return {"decision": "DENY", "reason": "permit_consumed", **states}
    return {"decision": "ALLOW", "reason": "recovery_clear", **states}


def commit_evidence_hash(bank_id: str, evidence_id: str) -> str:
    return hashlib.sha256(f"{bank_id}|{evidence_id}".encode("utf-8")).hexdigest()


def disable_owner(db: Any, agent_id: str) -> dict[str, Any]:
    """Revoke grants, clear tokens, and block the principal in one transaction."""
    from cognitive_memory.identity.grants import audit
    from cognitive_memory.identity.store import get_principal

    principal = get_principal(db, agent_id)
    if principal is None:
        raise BootstrapError("owner_missing")
    now = _now()
    meta = dict(principal.metadata or {})
    history = list(meta.get("governance_history") or [])
    for state in ("DISABLE_REQUESTED", "GRANTS_REVOKED", "TOKENS_INVALIDATED", "ACCESS_BLOCKED", "DISABLED"):
        history.append({"state": state, "at": now})
    meta["governance_history"] = history
    meta["governance_lifecycle"] = "DISABLED"
    meta["lifecycle"] = "DISABLED"
    with db.transaction() as conn:
        conn.execute(
            """
            UPDATE agent_grants
            SET revoked_at=COALESCE(revoked_at, ?), revoke_reason='owner_disabled', token_hash='', updated_at=?, revision=revision+1
            WHERE agent_id=? AND revoked_at IS NULL
            """,
            (now, now, agent_id),
        )
        conn.execute(
            "UPDATE identity_principals SET metadata_json=?, updated_at=? WHERE id=?",
            (json.dumps(meta, ensure_ascii=False), now, agent_id),
        )
        audit(db, agent_id=agent_id, action="owner_disable", decision="ok", resource="identity", detail={"lifecycle": "DISABLED"})
    invalidate_grant_cache(agent_id)
    return {"agent_id": agent_id, "governance_lifecycle": "DISABLED", "history": [item["state"] for item in history[-5:]]}


def _blocking_constant_used() -> None:
    _ = BLOCKING_LIFECYCLES
