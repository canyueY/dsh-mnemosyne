# -*- coding: utf-8 -*-
"""Public trust registry. Private keys are never stored here."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from cognitive_memory.storage.admitted_037 import PRODUCTION_TRUST_REGISTRY
from cognitive_memory.storage.isolated_037 import IsolatedMigrationError

LIFECYCLE = {"ACTIVE", "SUSPENDED", "EXPIRED", "REVOKED"}
ROLES = {"operation_approver", "execution_permit"}
MODES = {"Personal", "Team", "Enterprise"}
FIELDS = {
    "anchor_id", "public_key", "fingerprint", "purpose", "role", "created_at",
    "not_before", "expires_at", "revoked_at", "revision", "lifecycle",
    "governance_mode", "custodian_sid", "custodian_subject", "custody_proof",
}


def _now(moment: datetime | None = None) -> str:
    current = moment or datetime.now(timezone.utc)
    return current.strftime("%Y-%m-%dT%H:%M:%SZ")


def _stamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def empty_registry(mode: str = "Personal") -> dict:
    if mode not in MODES:
        raise IsolatedMigrationError("governance_mode_invalid", committed=False)
    return {"governance_mode": mode, "anchors": []}


def load_registry(path: Path) -> dict:
    registry = Path(path)
    if registry.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    if not registry.is_file():
        raise IsolatedMigrationError("trust_anchor_missing", committed=False)
    try:
        loaded = json.loads(registry.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False) from exc
    if loaded.get("governance_mode") not in MODES or not isinstance(loaded.get("anchors"), list):
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    return loaded


def save_registry(path: Path, document: dict) -> None:
    registry = Path(path)
    if registry.resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    registry.parent.mkdir(parents=True, exist_ok=True)
    temporary = registry.with_suffix(registry.suffix + ".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    temporary.replace(registry)


def _records(document: dict, anchor_id: str) -> list[dict]:
    return [item for item in document["anchors"] if item.get("anchor_id") == anchor_id]


def assert_pair(document: dict, approver: dict, executor: dict) -> None:
    mode = document["governance_mode"]
    if approver["fingerprint"] == executor["fingerprint"] or approver["role"] == executor["role"]:
        raise IsolatedMigrationError("key_role_conflict", committed=False)
    if approver["purpose"] != executor["purpose"]:
        raise IsolatedMigrationError("trust_anchor_role_mismatch", committed=False)
    if mode == "Personal":
        return
    if mode == "Team" and approver["custodian_subject"] == executor["custodian_subject"]:
        raise IsolatedMigrationError("team_requires_distinct_subjects", committed=False)
    if mode == "Enterprise":
        if approver["custodian_sid"] == executor["custodian_sid"]:
            raise IsolatedMigrationError("enterprise_requires_distinct_custodian", committed=False)
        if not approver.get("custody_proof") or not executor.get("custody_proof"):
            raise IsolatedMigrationError("enterprise_custody_unproven", committed=False)


def register_anchor(path: Path, record: dict, *, mode: str | None = None) -> dict:
    if Path(path).resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)
    if set(record) != FIELDS or record["role"] not in ROLES or record["lifecycle"] != "ACTIVE":
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    if record["revision"] != 1 or record["revoked_at"] is not None:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    document = load_registry(path) if Path(path).is_file() else empty_registry(mode or record["governance_mode"])
    if mode and document["governance_mode"] != mode:
        raise IsolatedMigrationError("governance_mode_invalid", committed=False)
    if record["governance_mode"] != document["governance_mode"]:
        raise IsolatedMigrationError("governance_mode_invalid", committed=False)
    if _records(document, record["anchor_id"]):
        raise IsolatedMigrationError("anchor_already_registered", committed=False)
    same_key = [
        item for item in document["anchors"]
        if item["fingerprint"] == record["fingerprint"] and item["lifecycle"] == "ACTIVE"
    ]
    if same_key:
        raise IsolatedMigrationError("key_role_conflict", committed=False)
    document["anchors"].append(dict(record))
    save_registry(path, document)
    return dict(record)


def rotate_anchor(path: Path, anchor_id: str, replacement: dict, *, now: datetime | None = None) -> dict:
    document = load_registry(path)
    current = active_anchor(document, anchor_id, role=replacement["role"], purpose=replacement["purpose"], now=now)
    for item in document["anchors"]:
        if item["anchor_id"] == anchor_id and item["revision"] == current["revision"]:
            item["lifecycle"] = "REVOKED"
            item["revoked_at"] = _now(now)
    created = dict(replacement)
    created["revision"] = int(current["revision"]) + 1
    created["lifecycle"] = "ACTIVE"
    created["revoked_at"] = None
    if set(created) != FIELDS:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    document["anchors"].append(created)
    save_registry(path, document)
    return created


def set_lifecycle(path: Path, anchor_id: str, revision: int, lifecycle: str, *, now: datetime | None = None) -> None:
    if lifecycle not in LIFECYCLE:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    document = load_registry(path)
    found = False
    for item in document["anchors"]:
        if item["anchor_id"] == anchor_id and int(item["revision"]) == int(revision):
            item["lifecycle"] = lifecycle
            if lifecycle == "REVOKED":
                item["revoked_at"] = _now(now)
            found = True
    if not found:
        raise IsolatedMigrationError("trust_anchor_not_admitted", committed=False)
    save_registry(path, document)


def active_anchor(document: dict, anchor_id: str, *, role: str, purpose: str, now: datetime | None = None) -> dict:
    moment = now or datetime.now(timezone.utc)
    matches = [
        item for item in document["anchors"]
        if item.get("anchor_id") == anchor_id and item.get("role") == role and item.get("purpose") == purpose
    ]
    if not matches:
        raise IsolatedMigrationError("trust_anchor_not_admitted", committed=False)
    current = max(matches, key=lambda item: int(item["revision"]))
    if int(current["revision"]) != max(int(item["revision"]) for item in matches):
        raise IsolatedMigrationError("anchor_revision_mismatch", committed=False)
    if current["lifecycle"] == "REVOKED":
        raise IsolatedMigrationError("trust_anchor_revoked", committed=False)
    if current["lifecycle"] == "SUSPENDED":
        raise IsolatedMigrationError("trust_anchor_suspended", committed=False)
    if current["lifecycle"] != "ACTIVE":
        raise IsolatedMigrationError("trust_anchor_expired", committed=False)
    if moment < _stamp(current["not_before"]) or moment >= _stamp(current["expires_at"]):
        raise IsolatedMigrationError("trust_anchor_expired", committed=False)
    cited = [
        item for item in matches
        if int(item["revision"]) == int(current["revision"]) and item is not current
    ]
    if cited:
        raise IsolatedMigrationError("anchor_revision_mismatch", committed=False)
    return current


def anchor_by_revision(document: dict, anchor_id: str, revision: int) -> dict:
    matches = [
        item for item in document["anchors"]
        if item.get("anchor_id") == anchor_id and int(item.get("revision", -1)) == int(revision)
    ]
    if len(matches) != 1:
        raise IsolatedMigrationError("anchor_revision_mismatch", committed=False)
    return matches[0]


def project_executor_trust(document: dict, cited: list[dict]) -> dict:
    """Public projection consumed by the existing executor. No private key material."""
    anchors = []
    for item in cited:
        anchors.append({
            "anchor_id": item["anchor_id"],
            "purpose": item["purpose"],
            "role": item["role"],
            "public_key": item["public_key"],
            "fingerprint": item["fingerprint"],
            "not_before": item["not_before"],
            "not_after": item["expires_at"],
        })
    return {"anchors": anchors}
