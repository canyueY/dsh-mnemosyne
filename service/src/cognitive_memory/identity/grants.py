# -*- coding: utf-8 -*-
"""同 Node 多 Agent 授权：权限 / Bank 范围 / 有效期 / 撤销 / 审计。

Node Bearer Token = 运维超管（不经 grant）。
Agent 须 agent_id + agent_token，且当前 grant 未撤销、未过期。
注册主体 ≠ 已授权（ENGINEERING_CONSTRAINTS）。
"""

from __future__ import annotations

import hashlib
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from cognitive_memory.identity.grant_cache import DEFAULT_GRANT_CACHE, invalidate_grant_cache
from cognitive_memory.identity.models import PrincipalKind, PrincipalUpsert
from cognitive_memory.identity.store import get_principal, upsert_principal
from cognitive_memory.storage.ids import new_id
from cognitive_memory.storage.write_profile import writes


class AgentAccessError(PermissionError):
    def __init__(self, message: str, *, code: str = "agent_denied"):
        super().__init__(message)
        self.code = code


BLOCKING_LIFECYCLES = frozenset({
    "DISABLE_REQUESTED",
    "GRANTS_REVOKED",
    "TOKENS_INVALIDATED",
    "ACCESS_BLOCKED",
    "DISABLED",
})


def _reject_if_access_blocked(db: Any, agent_id: str) -> None:
    """Fresh principal read. A cached grant cannot outlive a lifecycle block."""
    principal = get_principal(db, agent_id)
    if principal is None:
        return
    state = str((principal.metadata or {}).get("governance_lifecycle") or "")
    if state not in BLOCKING_LIFECYCLES:
        return
    invalidate_grant_cache(agent_id)
    raise AgentAccessError("access blocked", code="access_blocked")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_s() -> str:
    return _now().strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# Permissions a node administrator may place on a grant. Identity capabilities are not included.
GRANTABLE_PERMISSIONS = frozenset({"memory.read", "memory.write", "memory.delete", "memory.admin"})


def _normalize_permissions(permissions: list[str] | None) -> list[str]:
    if permissions is None:
        return ["memory.read"]
    if not isinstance(permissions, list) or not permissions:
        raise AgentAccessError("permission rejected", code="permission_rejected")
    out: list[str] = []
    seen: set[str] = set()
    for item in permissions:
        if not isinstance(item, str):
            raise AgentAccessError("permission rejected", code="permission_rejected")
        text = item.strip()
        if not text or text in seen or text not in GRANTABLE_PERMISSIONS:
            raise AgentAccessError("permission rejected", code="permission_rejected")
        seen.add(text)
        out.append(text)
    return out


def _require_banks(conn: Any, banks: list[str] | None) -> list[str]:
    """Reject missing, blank, duplicate and unknown banks. One code, no existence detail."""
    if not isinstance(banks, list) or not banks:
        raise AgentAccessError("bank rejected", code="bank_rejected")
    out: list[str] = []
    seen: set[str] = set()
    for item in banks:
        if not isinstance(item, str):
            raise AgentAccessError("bank rejected", code="bank_rejected")
        text = item.strip()
        if not text or text in seen:
            raise AgentAccessError("bank rejected", code="bank_rejected")
        seen.add(text)
        out.append(text)
    found = {
        str(row[0])
        for row in conn.execute(
            f"SELECT id FROM memory_banks WHERE id IN ({','.join('?' for _ in out)})",
            tuple(out),
        )
    }
    if found != set(out):
        raise AgentAccessError("bank rejected", code="bank_rejected")
    return out


def ensure_grant_tables(db: Any) -> None:
    """迁移 008 已建表；此处幂等兜底（测试/旧库）。"""
    from cognitive_memory.storage.write_profile import profile_restricted

    if getattr(db, "startup_read_only", False) or profile_restricted():
        with db.exclusive() as conn:
            found = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "agent_grants" in found and "agent_audit" in found:
            return
        if getattr(db, "startup_read_only", False):
            from cognitive_memory.storage.startup_mode import StartupReadOnlyError

            raise StartupReadOnlyError("grant_tables_missing")
    with db.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_grants (
              id TEXT PRIMARY KEY,
              agent_id TEXT NOT NULL,
              token_hash TEXT NOT NULL,
              permissions_json TEXT NOT NULL DEFAULT '[]',
              banks_json TEXT NOT NULL DEFAULT '[]',
              consent_json TEXT NOT NULL DEFAULT '{}',
              expires_at TEXT,
              revoked_at TEXT,
              revoke_reason TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL,
              updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_agent_grants_agent
              ON agent_grants(agent_id, revoked_at, expires_at)
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS agent_audit (
              id TEXT PRIMARY KEY,
              agent_id TEXT NOT NULL,
              action TEXT NOT NULL,
              resource TEXT NOT NULL DEFAULT '',
              decision TEXT NOT NULL,
              detail_json TEXT NOT NULL DEFAULT '{}',
              created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_agent_audit_agent
              ON agent_audit(agent_id, created_at)
            """
        )


@dataclass
class AgentGrant:
    id: str
    agent_id: str
    permissions: list[str]
    banks: list[str]
    token_hash: str
    expires_at: str | None
    revoked_at: str | None
    revoke_reason: str
    consent: dict[str, Any]
    created_at: str
    updated_at: str
    revision: int = 0

    def to_dict(self, *, include_hash: bool = False) -> dict[str, Any]:
        out = {
            "id": self.id,
            "agent_id": self.agent_id,
            "permissions": list(self.permissions),
            "banks": list(self.banks),
            "expires_at": self.expires_at,
            "revoked_at": self.revoked_at,
            "revoke_reason": self.revoke_reason,
            "consent": dict(self.consent),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "revision": int(self.revision or 0),
            "active": self.is_active(),
        }
        if include_hash:
            out["token_hash"] = self.token_hash
        return out

    def is_active(self, *, now: datetime | None = None) -> bool:
        if self.revoked_at:
            return False
        if not self.token_hash:
            return False
        exp = _parse_ts(self.expires_at)
        if exp and (now or _now()) >= exp:
            return False
        return True


def _row_to_grant(row: Any) -> AgentGrant:
    try:
        perms = json.loads(row["permissions_json"] or "[]")
    except json.JSONDecodeError:
        perms = []
    try:
        banks = json.loads(row["banks_json"] or "[]")
    except json.JSONDecodeError:
        banks = []
    try:
        consent = json.loads(row["consent_json"] or "{}")
    except json.JSONDecodeError:
        consent = {}
    return AgentGrant(
        id=str(row["id"]),
        agent_id=str(row["agent_id"]),
        permissions=[str(x) for x in perms if str(x).strip()],
        banks=[str(x) for x in banks if str(x).strip()],
        token_hash=str(row["token_hash"] or ""),
        expires_at=row["expires_at"],
        revoked_at=row["revoked_at"],
        revoke_reason=str(row["revoke_reason"] or "") if "revoke_reason" in row.keys() else "",
        consent=consent if isinstance(consent, dict) else {},
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        revision=int(row["revision"] or 0) if "revision" in row.keys() else 0,
    )


@writes("identity.agent.register")
def register_agent(
    db: Any,
    *,
    agent_id: str | None = None,
    display_name: str = "",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """仅登记主体；不发 token、不授权。"""
    ensure_grant_tables(db)
    body = PrincipalUpsert(
        id=agent_id,
        kind=PrincipalKind.AGENT,
        display_name=display_name or (agent_id or "agent"),
        metadata=dict(metadata or {}),
    )
    with db.transaction():
        p = upsert_principal(db, body)
        audit(db, agent_id=p.id, action="register", decision="ok", resource="identity")
    return {"registered": True, "authorized": False, "principal": p.model_dump()}


@writes("identity.grant.issue")
def issue_grant(
    db: Any,
    agent_id: str,
    *,
    permissions: list[str] | None = None,
    banks: list[str] | None = None,
    expires_in_sec: int | None = 86400 * 30,
    consent: dict[str, Any] | None = None,
    rotate_token: bool = True,
) -> dict[str, Any]:
    ensure_grant_tables(db)
    principal = get_principal(db, agent_id)
    if not principal:
        raise AgentAccessError(f"agent not registered: {agent_id}", code="not_registered")
    _reject_if_access_blocked(db, agent_id)
    if principal.kind not in (PrincipalKind.AGENT, PrincipalKind.EXTERNAL):
        raise AgentAccessError("grants only for agent/external", code="invalid_kind")

    now = _now()
    now_s = _now_s()
    expires_at = None
    if expires_in_sec is not None and int(expires_in_sec) > 0:
        expires_at = (now + timedelta(seconds=int(expires_in_sec))).strftime("%Y-%m-%dT%H:%M:%SZ")

    perms = _normalize_permissions(permissions)
    token_plain = secrets.token_urlsafe(32)
    token_h = hash_token(token_plain)
    gid = new_id("agr")
    with db.transaction() as conn:
        bks = _require_banks(conn, banks)
        row = conn.execute("SELECT metadata_json FROM identity_principals WHERE id=?", (agent_id,)).fetchone()
        meta = json.loads(row[0] or "{}") if row else {}
        if str(meta.get("governance_lifecycle") or "") in BLOCKING_LIFECYCLES:
            raise AgentAccessError("access blocked", code="access_blocked")
        if not rotate_token:
            current = conn.execute(
                """
                SELECT token_hash FROM agent_grants
                WHERE agent_id=? AND revoked_at IS NULL
                ORDER BY created_at DESC LIMIT 1
                """,
                (agent_id,),
            ).fetchone()
            if current and current[0]:
                token_h = str(current[0])
                token_plain = None
        conn.execute(
            """
            UPDATE agent_grants
            SET revoked_at=?, revoke_reason=?, updated_at=?, revision=revision+1
            WHERE agent_id=? AND revoked_at IS NULL
            """,
            (now_s, "superseded", now_s, agent_id),
        )
        conn.execute(
            """
            INSERT INTO agent_grants(
              id, agent_id, token_hash, permissions_json, banks_json,
              consent_json, expires_at, revoked_at, revoke_reason, created_at, updated_at,
              revision
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, '', ?, ?, 1)
            """,
            (
                gid,
                agent_id,
                token_h,
                json.dumps(perms, ensure_ascii=False),
                json.dumps(bks, ensure_ascii=False),
                json.dumps(consent or {"user_consent": True}, ensure_ascii=False),
                expires_at,
                now_s,
                now_s,
            ),
        )
        audit(
            db,
            agent_id=agent_id,
            action="issue_grant",
            decision="ok",
            resource="grant",
            detail={"grant_id": gid, "permissions": perms, "banks": bks, "expires_at": expires_at},
        )
    invalidate_grant_cache(agent_id)
    grant = get_grant_by_id(db, gid)
    out: dict[str, Any] = {
        "ok": True,
        "grant": grant.to_dict() if grant else None,
        "note": "token shown once; store securely",
    }
    if token_plain:
        out["agent_token"] = token_plain
    return out


def get_grant_by_id(db: Any, grant_id: str) -> AgentGrant | None:
    ensure_grant_tables(db)
    conn = db.connect()
    row = conn.execute("SELECT * FROM agent_grants WHERE id=?", (grant_id,)).fetchone()
    return _row_to_grant(row) if row else None


def get_active_grant(db: Any, agent_id: str) -> AgentGrant | None:
    ensure_grant_tables(db)
    conn = db.connect()
    rows = conn.execute(
        """
        SELECT * FROM agent_grants
        WHERE agent_id=?
        ORDER BY created_at DESC
        LIMIT 20
        """,
        (agent_id,),
    ).fetchall()
    now = _now()
    for row in rows:
        g = _row_to_grant(row)
        if g.is_active(now=now):
            return g
    return None


def list_grants(db: Any, *, limit: int = 200, agent_id: str | None = None) -> list[dict[str, Any]]:
    ensure_grant_tables(db)
    lim = max(1, min(int(limit or 200), 1000))
    conn = db.connect()
    if agent_id:
        rows = conn.execute(
            """
            SELECT * FROM agent_grants WHERE agent_id=?
            ORDER BY created_at DESC LIMIT ?
            """,
            (agent_id, lim),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM agent_grants ORDER BY created_at DESC LIMIT ?",
            (lim,),
        ).fetchall()
    return [_row_to_grant(r).to_dict() for r in rows]


@writes("identity.grant.revoke")
def revoke_grant(db: Any, agent_id: str, *, reason: str = "") -> dict[str, Any]:
    ensure_grant_tables(db)
    grant = get_active_grant(db, agent_id)
    if not grant:
        invalidate_grant_cache(agent_id)
        return {"ok": False, "error": "not_found"}
    now_s = _now_s()
    with db.transaction() as conn:
        conn.execute(
            """
            UPDATE agent_grants
            SET revoked_at=?, revoke_reason=?, token_hash='', updated_at=?, revision=revision+1
            WHERE agent_id=? AND revoked_at IS NULL
            """,
            (now_s, reason or "revoked", now_s, agent_id),
        )
        audit(
            db,
            agent_id=agent_id,
            action="revoke",
            decision="ok",
            resource="grant",
            detail={"reason": reason, "grant_id": grant.id},
        )
    dropped = invalidate_grant_cache(agent_id)
    return {
        "ok": True,
        "agent_id": agent_id,
        "revoked_at": now_s,
        "grant_id": grant.id,
        "cache_invalidated": True,
        "cache_dropped": dropped,
    }


def authenticate_agent(db: Any, agent_id: str, token: str) -> AgentGrant:
    """Authorize from the current database row. A cached snapshot cannot outlive a revoke."""
    _reject_if_access_blocked(db, agent_id)
    token_h = hash_token(token) if token else ""
    grant = get_active_grant(db, agent_id)
    cached = DEFAULT_GRANT_CACHE.get(agent_id)
    if cached and (
        grant is None
        or str(cached.get("id") or "") != grant.id
        or int(cached.get("revision") or 0) != int(grant.revision)
        or cached.get("revoked_at")
    ):
        invalidate_grant_cache(agent_id)
    if grant is not None:
        if not token_h or not secrets.compare_digest(grant.token_hash, token_h):
            raise AgentAccessError("invalid agent token", code="bad_token")
        snap = grant.to_dict(include_hash=True)
        snap["consent"] = dict(grant.consent)
        DEFAULT_GRANT_CACHE.put(agent_id, snap)
        return grant
    rows = list_grants(db, agent_id=agent_id, limit=1)
    if not rows:
        raise AgentAccessError("no grant", code="no_grant")
    if rows[0].get("revoked_at"):
        raise AgentAccessError("grant revoked", code="revoked")
    raise AgentAccessError("grant expired", code="expired")


def _audit_detail(code: str, permission: str, bank: str | None) -> dict[str, Any]:
    """Decision metadata only. Object bodies and foreign ids are not copied here."""
    return {"code": code, "permission": permission, "bank": bank}


def _persist_access_audit(db: Any, **kwargs: Any) -> None:
    """Write the audit after the decision is fixed. Read-only mode skips the write."""
    if getattr(db, "startup_read_only", False):
        return
    try:
        audit(db, **kwargs)
    except Exception:
        return


def require_agent_access(
    db: Any,
    agent_id: str,
    token: str,
    *,
    permission: str,
    bank: str | None = None,
    resource: str = "",
    audit_deny: bool = True,
) -> AgentGrant:
    try:
        grant = authenticate_agent(db, agent_id, token)
        if permission not in grant.permissions:
            raise AgentAccessError(
                f"permission denied: {permission}",
                code="permission_denied",
            )
        if bank and bank not in grant.banks:
            raise AgentAccessError(
                f"bank access denied: {bank}",
                code="bank_denied",
            )
    except AgentAccessError as exc:
        if audit_deny:
            _persist_access_audit(
                db,
                agent_id=agent_id or "",
                action="access",
                decision="deny",
                resource=resource or permission,
                detail=_audit_detail(exc.code, permission, bank),
            )
        raise
    if getattr(db, "startup_read_only", False):
        return grant
    audit(
        db,
        agent_id=agent_id,
        action="access",
        decision="allow",
        resource=resource or permission,
        detail={"permission": permission, "bank": bank, "grant_id": grant.id},
    )
    return grant


@writes("identity.audit.append")
def audit(
    db: Any,
    *,
    agent_id: str,
    action: str,
    decision: str,
    resource: str = "",
    detail: dict[str, Any] | None = None,
) -> str:
    ensure_grant_tables(db)
    aid = new_id("aaud")
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO agent_audit(
              id, agent_id, action, resource, decision, detail_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid,
                agent_id,
                action,
                resource,
                decision,
                json.dumps(detail or {}, ensure_ascii=False),
                _now_s(),
            ),
        )
    return aid


def list_audit(
    db: Any,
    *,
    agent_id: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    ensure_grant_tables(db)
    lim = max(1, min(int(limit or 100), 500))
    conn = db.connect()
    if agent_id:
        rows = conn.execute(
            """
            SELECT * FROM agent_audit
            WHERE agent_id=?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (agent_id, lim),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT * FROM agent_audit
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (lim,),
        ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        try:
            detail = json.loads(r["detail_json"] or "{}")
        except json.JSONDecodeError:
            detail = {}
        out.append(
            {
                "id": r["id"],
                "agent_id": r["agent_id"],
                "action": r["action"],
                "resource": r["resource"],
                "decision": r["decision"],
                "detail": detail,
                "created_at": r["created_at"],
            }
        )
    return out
