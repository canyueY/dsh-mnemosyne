# -*- coding: utf-8 -*-
"""Public trust registry. Private keys are never stored here."""
from __future__ import annotations

import hashlib
import json
import os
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


def _seal_path(path: Path) -> Path:
    return Path(str(path) + ".seal")


def _journal_path(path: Path) -> Path:
    return Path(str(path) + ".revocations.jsonl")


def _refuse_production(path: Path) -> None:
    if Path(path).resolve() == PRODUCTION_TRUST_REGISTRY.resolve():
        raise IsolatedMigrationError("production_registry_not_confirmed", committed=False)


def publish_registry(temporary: Path, registry: Path) -> None:
    from cognitive_memory.storage.registry_durability import replace_flushed
    replace_flushed(temporary, registry)


def _remember_revocation(path: Path, record: dict, when: str) -> None:
    journal = _journal_path(path)
    line = json.dumps({
        "anchor_id": record["anchor_id"],
        "fingerprint": record["fingerprint"],
        "revision": int(record["revision"]),
        "revoked_at": when,
    }, sort_keys=True)
    with journal.open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def _assert_not_rolled_back(path: Path, document: dict) -> None:
    journal = _journal_path(path)
    if not journal.is_file():
        return
    revoked = set()
    for line in journal.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            revoked.add(str(item["fingerprint"]))
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise IsolatedMigrationError("trust_anchor_malformed", committed=False) from exc
    for record in document["anchors"]:
        if record.get("lifecycle") == "ACTIVE" and record.get("fingerprint") in revoked:
            raise IsolatedMigrationError("registry_rolled_back", committed=False)


def verify_public_material(record: dict) -> None:
    import base64
    try:
        raw = base64.b64decode(str(record["public_key"]), validate=True)
    except Exception as exc:
        raise IsolatedMigrationError("public_key_malformed", committed=False) from exc
    if len(raw) != 32 or hashlib.sha256(raw).hexdigest() != record.get("fingerprint"):
        raise IsolatedMigrationError("fingerprint_mismatch", committed=False)


def assert_clock(document: dict, now: datetime) -> None:
    created = [_stamp(item["created_at"]) for item in document["anchors"]]
    if created and now < min(created):
        raise IsolatedMigrationError("trust_clock_rejected", committed=False)


def load_registry(path: Path) -> dict:
    registry = Path(path)
    _refuse_production(registry)
    if not registry.is_file():
        raise IsolatedMigrationError("trust_anchor_missing", committed=False)
    try:
        raw = registry.read_bytes()
    except OSError as exc:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False) from exc
    seal = _seal_path(registry)
    if not seal.is_file():
        raise IsolatedMigrationError("registry_seal_missing", committed=False)
    try:
        recorded = seal.read_text(encoding="ascii").strip()
    except OSError as exc:
        raise IsolatedMigrationError("registry_seal_missing", committed=False) from exc
    if recorded != hashlib.sha256(raw).hexdigest():
        raise IsolatedMigrationError("registry_replaced", committed=False)
    try:
        loaded = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False) from exc
    if loaded.get("governance_mode") not in MODES or not isinstance(loaded.get("anchors"), list):
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    _assert_not_rolled_back(registry, loaded)
    return loaded


LAST_DIRECTORY_SYNC = "not_attempted"


def _sync_written_file(temporary: Path) -> str:
    """Flush the file. Windows does not provide a reliable directory fsync."""
    global LAST_DIRECTORY_SYNC
    with temporary.open("rb+") as handle:
        handle.flush()
        os.fsync(handle.fileno())
    try:
        descriptor = os.open(str(temporary.parent), os.O_RDONLY)
    except OSError:
        LAST_DIRECTORY_SYNC = "file_fsync_only"
        return LAST_DIRECTORY_SYNC
    try:
        os.fsync(descriptor)
    except OSError:
        LAST_DIRECTORY_SYNC = "file_fsync_only"
        return LAST_DIRECTORY_SYNC
    finally:
        os.close(descriptor)
    LAST_DIRECTORY_SYNC = "directory_fsync"
    return LAST_DIRECTORY_SYNC


def save_registry(path: Path, document: dict, *, crash_point: str | None = None) -> None:
    registry = Path(path)
    _refuse_production(registry)
    registry.parent.mkdir(parents=True, exist_ok=True)

    def _stop(name: str, code: str = "registry_write_failed") -> None:
        if crash_point == name:
            raise IsolatedMigrationError(code, committed=False)

    _stop("before_temp")
    temporary = registry.with_suffix(registry.suffix + ".tmp")
    raw = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    temporary.write_bytes(raw)
    if crash_point == "during_temp":
        temporary.write_bytes(raw[:4])
        temporary.unlink(missing_ok=True)
        raise IsolatedMigrationError("registry_write_failed", committed=False)
    _stop("before_flush")
    _sync_written_file(temporary)
    _stop("after_flush")
    from cognitive_memory.storage.registry_durability import commit_generation, keep_previous
    keep_previous(registry)
    _stop("before_replace")
    try:
        publish_registry(temporary, registry)
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise IsolatedMigrationError("registry_write_failed", committed=False) from exc
    if crash_point in {"after_replace", "before_generation"}:
        raise IsolatedMigrationError("registry_uncommitted", committed=False)
    digest = hashlib.sha256(raw).hexdigest()
    _seal_path(registry).write_text(digest, encoding="ascii")
    commit_generation(registry, digest)
    _stop("after_generation")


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
    if mode == "Team":
        if not approver.get("custodian_sid") or not executor.get("custodian_sid"):
            raise IsolatedMigrationError("team_requires_distinct_subjects", committed=False)
        if approver["custodian_sid"] == executor["custodian_sid"]:
            raise IsolatedMigrationError("team_requires_distinct_subjects", committed=False)
    if mode == "Enterprise":
        if approver["custodian_sid"] == executor["custodian_sid"]:
            raise IsolatedMigrationError("enterprise_requires_distinct_custodian", committed=False)
        if not approver.get("custody_proof") or not executor.get("custody_proof"):
            raise IsolatedMigrationError("enterprise_custody_unproven", committed=False)


def register_anchor(path: Path, record: dict, *, mode: str | None = None) -> dict:
    _refuse_production(path)
    verify_public_material(record)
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
    verify_public_material(created)
    if set(created) != FIELDS:
        raise IsolatedMigrationError("trust_anchor_malformed", committed=False)
    _remember_revocation(path, current, _now(now))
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
            if item["lifecycle"] == "REVOKED" and lifecycle != "REVOKED":
                raise IsolatedMigrationError("revoked_anchor_not_restored", committed=False)
            if item["lifecycle"] == "EXPIRED" and lifecycle == "ACTIVE":
                raise IsolatedMigrationError("expired_anchor_not_restored", committed=False)
            if lifecycle == "REVOKED":
                item["revoked_at"] = _now(now)
                _remember_revocation(path, item, item["revoked_at"])
            item["lifecycle"] = lifecycle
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
