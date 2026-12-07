"""Scoped peer mailbox on the existing events/inbox ledger."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import secrets
from typing import Annotated, Literal

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from cognitive_memory.events.contract import PEER_CAPABILITIES as CAPABILITIES, PEER_EVENT_TYPE as EVENT
from cognitive_memory.governance.access import resolve_access
from cognitive_memory.identity.grants import hash_token, read_grant_on_connection

ID = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")]
Code = Literal["candidate", "needs_review", "deferred"]


class Notice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    bank_id: ID
    recipient: ID
    delivery_key: ID
    schema_version: Literal[1, 2]
    code: Code
    correlation_id: ID | None = None


def negotiate(versions, required):
    if not versions or not required <= {"notice", "ack", "review_status"}:
        raise HTTPException(406, detail="event_contract_unsupported")
    for version in sorted(CAPABILITIES, reverse=True):
        if version in versions and required <= set(CAPABILITIES[version]):
            return {"schema_version": version, "capabilities": CAPABILITIES[version],
                    "delivery": "at_least_once_until_ack", "effect": "notification_only",
                    "unknown_fields": "reject_on_send_ignore_on_read"}
    raise HTTPException(406, detail="event_contract_unsupported")


def _scope(conn, request, access, bank, permission):
    grant = read_grant_on_connection(conn, access.grant_id)
    raw = request.headers.get("x-agent-token") or ""
    if (not grant or not grant.is_active() or grant.agent_id != access.actor_id or bank not in grant.banks
            or permission not in grant.permissions or not secrets.compare_digest(grant.token_hash, hash_token(raw))):
        raise HTTPException(403, detail="event_scope_denied")


def _recipient(conn, bank, agent):
    refs = conn.execute("SELECT id FROM agent_grants WHERE agent_id=?", (agent,)).fetchall()
    return any(grant.is_active() and bank in grant.banks and "memory.read" in grant.permissions
               for row in refs if (grant := read_grant_on_connection(conn, row[0])))


def register_peer_routes(app, db, pref):
    base = pref + "/events/peer"

    @app.get(base + "/contract")
    def contract(request: Request, versions: str = Query("2,1", max_length=24), require: str = Query("notice", max_length=90)):
        resolve_access(request, permission="memory.read", resource="events.peer.contract")
        return negotiate({int(value) for value in versions.split(",") if value in {"1", "2"}},
                         set(filter(None, require.split(","))))

    @app.post(base)
    def publish(body: Notice, request: Request):
        access = resolve_access(request, permission="memory.write", bank=body.bank_id,
                                resource="events.peer.publish", allow_node=False)
        canary_grants = getattr(request.state, "release_canary_grants", None)
        if canary_grants is not None and access.grant_id not in canary_grants:
            raise HTTPException(403, detail="release_canary_scope")
        if body.schema_version == 1 and (body.code != "candidate" or body.correlation_id):
            raise HTTPException(406, detail="event_capability_required")
        if access.actor_id == body.recipient:
            raise HTTPException(422, detail="distinct_peer_required")
        now = datetime.now(timezone.utc).isoformat()
        id_input = json.dumps([body.bank_id, access.actor_id, body.delivery_key], separators=(",", ":"))
        ref = "peer_" + sha256(id_input.encode()).hexdigest()
        payload = body.model_dump(exclude={"delivery_key", "schema_version"}, exclude_none=True)
        payload["sender"] = access.actor_id
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        with db.transaction() as conn:
            _scope(conn, request, access, body.bank_id, "memory.write")
            if not _recipient(conn, body.bank_id, body.recipient):
                raise HTTPException(404, detail="peer_unavailable")
            prior = conn.execute("SELECT event_version,payload_json FROM events WHERE event_id=? AND event_type=?",
                                 (ref, EVENT)).fetchone()
            if prior and tuple(prior) != (body.schema_version, encoded):
                raise HTTPException(409, detail="event_delivery_key_conflict")
            if prior is None:
                conn.execute(
                    """INSERT INTO events(event_id,event_type,event_version,occurred_at,recorded_at,producer,
                       payload_version,payload_json) VALUES(?,?,?,?,?,?,?,?)""",
                    (ref, EVENT, body.schema_version, now, now, access.actor_id, body.schema_version, encoded),
                )
        return {"event_id": ref, "duplicate": prior is not None, "state": "accepted"}

    @app.get(base)
    def pending(request: Request, bank_id: ID, version: Literal["1", "2"] = "2",
                limit: int = Query(32, ge=1, le=100)):
        access = resolve_access(request, permission="memory.read", bank=bank_id,
                                resource="events.peer.read", allow_node=False)
        with db.exclusive() as conn:
            _scope(conn, request, access, bank_id, "memory.read")
            rows = conn.execute(
                """SELECT e.event_id,e.event_version,e.recorded_at,e.payload_json FROM events e
                   WHERE e.event_type=? AND json_extract(e.payload_json,'$.bank_id')=?
                     AND json_extract(e.payload_json,'$.recipient')=?
                     AND NOT EXISTS(SELECT 1 FROM inbox WHERE event_id=e.event_id)
                   ORDER BY e.recorded_at,e.event_id LIMIT ?""", (EVENT, bank_id, access.actor_id, limit),
            ).fetchall()
        delivered = []
        for row in rows:
            raw = json.loads(row["payload_json"])
            if row["event_version"] not in CAPABILITIES:
                # Preserve the row for a compatible consumer and advertise only its version.
                delivered.append({"status": "unsupported_version", "schema_version": row["event_version"]})
                continue
            keys = ("bank_id", "recipient", "sender", "code", "correlation_id") if version == "2" else (
                "bank_id", "recipient", "sender")
            payload = {key: raw[key] for key in keys if key in raw}
            if version == "1":
                payload["code"] = "candidate"
            delivered.append({"event_id": row["event_id"], "event_type": EVENT, "schema_version": int(version),
                              "recorded_at": row["recorded_at"], "payload": payload,
                              "downgraded": int(version) < row["event_version"]})
        return {"schema_version": int(version), "events": delivered}

    @app.post(base + "/{peer_event_id}/ack")
    def acknowledge(request: Request, peer_event_id: ID, bank_id: ID):
        access = resolve_access(request, permission="memory.read", bank=bank_id,
                                resource="events.peer.ack", allow_node=False)
        with db.transaction() as conn:
            _scope(conn, request, access, bank_id, "memory.read")
            row = conn.execute(
                """SELECT event_version FROM events WHERE event_id=? AND event_type=?
                   AND json_extract(payload_json,'$.bank_id')=? AND json_extract(payload_json,'$.recipient')=?""",
                (peer_event_id, EVENT, bank_id, access.actor_id),
            ).fetchone()
            if row is None or row[0] not in CAPABILITIES:
                raise HTTPException(404, detail="peer_event_unavailable")
            inserted = conn.execute(
                "INSERT OR IGNORE INTO inbox(event_id,consumer,processed_at) VALUES(?,?,?)",
                (peer_event_id, access.actor_id, datetime.now(timezone.utc).isoformat()),
            )
            return {"event_id": peer_event_id, "state": "acknowledged", "duplicate": inserted.rowcount == 0}
