"""Shared persisted Permit issuance, authorization, and receipt integrity."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import secrets
from cognitive_memory.core.service import MemoryService
from cognitive_memory.identity.grants import hash_token, read_grant_on_connection

class PermitError(ValueError):
    """Machine-readable rejection. No input values are included in the message."""


@dataclass(frozen=True)
class GrantCredentials:
    agent_id: str
    grant_id: str
    agent_token: str


@dataclass(frozen=True)
class PermitCredentials:
    permit_id: str
    permit_token: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha(value):
    return sha256(value.encode("utf-8")).hexdigest()


def _authorize(conn, access, bank, revision=None, *, banks=None, permission="memory.write"):
    required = set(banks) if banks else {bank}
    grant = read_grant_on_connection(conn, access.grant_id)
    if (not grant or not grant.is_active() or grant.agent_id != access.agent_id
            or not required or "" in required or not required.issubset(grant.banks) or permission not in grant.permissions
            or revision is not None and grant.revision != revision
            or not secrets.compare_digest(grant.token_hash, hash_token(access.agent_token))):
        raise PermitError("grant_denied")
    return grant


def _load(conn, access, permit):
    row = conn.execute("SELECT * FROM change_permits WHERE permit_id=?", (permit.permit_id,)).fetchone()
    if (not row or row["grant_id"] != access.grant_id or row["agent_id"] != access.agent_id
            or not secrets.compare_digest(row["token_hash"], hash_token(permit.permit_token))):
        raise PermitError("permit_denied")
    authorize_row(conn, access, row)
    return row


def authorize_row(conn, access, row):
    scope = json.loads(row["authority_json"]) if row["authority_json"] else {}
    return _authorize(conn, access, row["bank_id"], row["grant_revision"], **scope)


def _receipt(row):
    raw = row["receipt_json"]
    if raw is None:
        return None
    if not secrets.compare_digest(_sha(raw), row["receipt_sha256"]):
        raise PermitError("receipt_integrity_failure")
    doc = json.loads(raw)
    if any(doc.get(key) != row[key] for key in (
        "permit_id", "round_id", "operation", "bank_id", "grant_id", "grant_revision",
        "intent_sha256", "consumed_at",
    )):
        raise PermitError("receipt_binding_mismatch")
    if row["request_sha256"] is not None and doc.get("request_sha256") != row["request_sha256"]:
        raise PermitError("receipt_binding_mismatch")
    if row["authority_json"] and doc.get("authority") != json.loads(row["authority_json"]):
        raise PermitError("receipt_binding_mismatch")
    return {"receipt": doc, "receipt_sha256": row["receipt_sha256"]}


def lookup(service: MemoryService, *, access: GrantCredentials, permit: PermitCredentials) -> dict:
    """Read-only reconciliation. An unanswered lookup never retries a business write."""
    with service.db.exclusive() as conn:
        row = _load(conn, access, permit)
        result = _receipt(row)
        return {"status": "committed", **result} if result else {
            "status": "not_consumed", "permit_id": permit.permit_id,
        }



def _issue_row(conn, *, access, bank, operation, target, intent, ttl_seconds, request=None, at=None, authority=None):
    if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 600:
        raise PermitError("invalid_permit_ttl")
    grant = _authorize(conn, access, bank, **(authority or {}))
    permit_id = "cp_" + secrets.token_hex(16)
    token = secrets.token_urlsafe(32)
    at = at or _now()
    expires_at = (at + timedelta(seconds=ttl_seconds)).isoformat()
    conn.execute(
        """INSERT INTO change_permits
           (permit_id,token_hash,grant_id,agent_id,grant_revision,bank_id,operation,
            round_id,intent_sha256,issued_at,expires_at,request_sha256,authority_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (permit_id, hash_token(token), grant.id, grant.agent_id, grant.revision, bank,
         operation, target, intent, at.isoformat(), expires_at, request, _encode(authority) if authority else None),
    )
    return {"permit_id": permit_id, "permit_token": token, "expires_at": expires_at,
            "operation": operation, "round_id": target}


def _consume(conn, row, *, effects, now, extra=None):
    if now >= datetime.fromisoformat(row["expires_at"]):
        raise PermitError("permit_expired")
    doc = {"schema": 1, **{key:row[key] for key in (
        "permit_id", "round_id", "operation", "bank_id", "grant_id", "grant_revision", "intent_sha256",
    )}, "consumed_at": now.isoformat(), "effects": effects}
    if row["authority_json"]:
        doc["authority"] = json.loads(row["authority_json"])
    if extra is not None:
        doc.update(extra)
    encoded = _encode(doc)
    checksum = _sha(encoded)
    updated = conn.execute(
        """UPDATE change_permits SET consumed_at=?,receipt_json=?,receipt_sha256=?
           WHERE permit_id=? AND consumed_at IS NULL""",
        (doc["consumed_at"], encoded, checksum, row["permit_id"]),
    )
    if updated.rowcount != 1:
        raise PermitError("permit_already_consumed")
    return {"status": "committed", "replayed": False, "receipt": doc, "receipt_sha256": checksum}
