# -*- coding: utf-8 -*-
"""Cross-bank dependency leaves. A source transaction never writes a consumer belief."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cognitive_memory.judgment.truth_value import TruthValue
from cognitive_memory.storage.ids import new_id
from cognitive_memory.tms.engine import TruthMaintenanceEngine

SOURCE_TYPES = frozenset({"evidence", "claim", "knowledge", "observation", "strategy"})
DEPENDENCY_STATUSES = frozenset({
    "ACTIVE",
    "SOURCE_REVOKED",
    "SOURCE_EXPIRED",
    "ACCESS_UNAVAILABLE",
    "STALE",
    "REVALIDATION_REQUIRED",
    "RETIRED",
})
EVAL_STATUSES = frozenset({
    "QUEUED",
    "RUNNING",
    "COMPLETED",
    "FAILED",
    "BLOCKED",
    "BUDGET_EXCEEDED",
})
EVENT_TYPES = frozenset({
    "tms.dependency.created",
    "tms.dependency.changed",
    "tms.dependency.invalidated",
    "tms.belief.recompute_requested",
    "tms.belief.recomputed",
    "tms.evaluation.failed",
})
_SECRET_KEYS = frozenset({
    "content", "body", "text", "proof", "evidence_body", "surface", "ast_json",
})
_MAX_RETRIES = 3


class FederationError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _phase(name: str) -> None:
    """Real process death for closure tests. In-process callers are unchanged."""
    if os.environ.get("M2A81_CRASH") != name:
        return
    os._exit(90)


def _crash_point(crash_at: str | None, name: str) -> None:
    """Test hook. An OS kill waits on a marker; otherwise the point raises."""
    if crash_at != name:
        return
    marker = os.environ.get("M2A72_MARKER")
    if os.environ.get("M2A72_OS_KILL") == "1" and marker:
        Path(marker).write_text(name, encoding="utf-8")
        time.sleep(120)
        return
    raise FederationError("crash:" + name)


def _hold(name: str) -> None:
    """Test barrier. The caller waits until another process writes the release file."""
    if os.environ.get("M2A73_HOLD") != name:
        return
    marker = os.environ.get("M2A73_MARKER")
    release = os.environ.get("M2A73_RELEASE")
    if not marker or not release:
        return
    Path(marker).write_text(name, encoding="utf-8")
    deadline = time.time() + 20
    while time.time() < deadline:
        if Path(release).exists():
            return
        time.sleep(0.05)
    raise FederationError("hold_timeout")


def _refuse_production(db: Any) -> None:
    path = str(getattr(db, "path", "") or "").lower()
    if "mnemosyne memory bank" in path or "production-backup" in path:
        raise FederationError("production_forbidden")


def _loads(raw: str | None, fallback: Any) -> Any:
    try:
        return json.loads(raw or "")
    except json.JSONDecodeError:
        return fallback


def _public_payload(payload: dict[str, Any]) -> dict[str, Any]:
    if any(key in payload for key in _SECRET_KEYS):
        raise FederationError("payload_secret")
    allowed = {
        "source_bank_id",
        "source_object_ref",
        "source_object_type",
        "source_revision",
        "lifecycle",
        "belief",
        "dependency_id",
        "consumer_bank_id",
        "consumer_instance_id",
        "grant_revision",
        "evaluation_status",
        "event_sequence",
        "schema_version",
        "correlation_id",
        "state_reason",
        "expired_at",
    }
    return {key: payload[key] for key in allowed if key in payload}


def _emit(conn: sqlite3.Connection, event_type: str, payload: dict[str, Any]) -> str:
    if event_type not in EVENT_TYPES:
        raise FederationError("event_type_rejected")
    body = _public_payload(payload)
    eid = new_id("evt")
    now = _now()
    conn.execute(
        """
        INSERT INTO events(
          event_id, event_type, event_version, occurred_at, recorded_at,
          producer, correlation_id, causation_id, payload_version, payload_json
        ) VALUES (?, ?, 1, ?, ?, 'cbcc-federation', NULL, NULL, 1, ?)
        """,
        (eid, event_type, now, now, json.dumps(body, ensure_ascii=False, sort_keys=True)),
    )
    conn.execute(
        """
        INSERT INTO outbox(event_id, status, attempts, next_attempt_at, created_at, updated_at)
        VALUES (?, 'pending', 0, ?, ?, ?)
        """,
        (eid, now, now, now),
    )
    return eid


def _belief_targets(conn: sqlite3.Connection, source_bank_id: str, source_object_ref: str) -> list[str]:
    """Consumers that actually depend on this object. No dependents means a local receipt, not a broadcast."""
    rows = conn.execute(
        """
        SELECT DISTINCT consumer_bank_id FROM cross_bank_dependency
        WHERE source_bank_id=? AND source_object_ref=?
        """,
        (source_bank_id, source_object_ref),
    ).fetchall()
    targets = [str(row["consumer_bank_id"]) for row in rows]
    return targets or [source_bank_id]


def _emit_scoped_belief(conn: sqlite3.Connection, notify: dict[str, Any]) -> list[str]:
    emitted = []
    for bank in _belief_targets(conn, str(notify["source_bank_id"]), str(notify["source_object_ref"])):
        body = dict(notify)
        body["consumer_bank_id"] = bank
        emitted.append(_emit(conn, "tms.belief.recomputed", body))
    return emitted


def _mark_outbox_sent(conn: sqlite3.Connection, event_ids: list[str]) -> None:
    now = _now()
    for event_id in event_ids:
        conn.execute(
            "UPDATE outbox SET status='sent', updated_at=? WHERE event_id=? AND status='pending'",
            (now, event_id),
        )


def _parse_utc(value: str) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def grant_block_reason(row: sqlite3.Row | None, *, now: datetime | None = None) -> str:
    """Empty, naive, or unreadable expiry is not a usable grant. now >= expires_at is expired."""
    if row is None:
        return "no_grant"
    if row["revoked_at"]:
        return "grant_revoked"
    expires = _parse_utc(str(row["expires_at"] or ""))
    if not str(row["expires_at"] or "").strip():
        return "grant_expiry_missing"
    if expires is None:
        return "grant_expiry_unreadable"
    current = now or datetime.now(timezone.utc)
    if current >= expires:
        return "grant_expired"
    return ""


def _grant_row(conn: sqlite3.Connection, agent_id: str) -> sqlite3.Row | None:
    return conn.execute(
        """
        SELECT * FROM agent_grants
        WHERE agent_id=? AND revoked_at IS NULL
        ORDER BY created_at DESC LIMIT 1
        """,
        (agent_id,),
    ).fetchone()


def _active_grant(conn: sqlite3.Connection, agent_id: str) -> sqlite3.Row | None:
    row = _grant_row(conn, agent_id)
    if grant_block_reason(row):
        return None
    return row


def _grant_banks(row: sqlite3.Row | None) -> list[str]:
    if row is None:
        return []
    return [str(item) for item in _loads(row["banks_json"], [])]


def _require_grant(conn: sqlite3.Connection, agent_id: str, bank: str, permission: str) -> sqlite3.Row:
    raw = _grant_row(conn, agent_id)
    reason = grant_block_reason(raw)
    if reason:
        raise FederationError(reason)
    row = raw
    if row is None:
        raise FederationError("no_grant")
    perms = [str(item) for item in _loads(row["permissions_json"], [])]
    if permission not in perms or bank not in _grant_banks(row):
        raise FederationError("bank_denied")
    return row


def _source_exists(conn: sqlite3.Connection, bank: str, ref: str, source_type: str) -> None:
    if source_type not in SOURCE_TYPES:
        raise FederationError("source_type_rejected")
    if source_type == "evidence":
        row = conn.execute("SELECT bank_id FROM evidences WHERE id=?", (ref,)).fetchone()
        if row is None or str(row["bank_id"]) != bank:
            raise FederationError("source_missing")
        return
    if source_type == "claim":
        row = conn.execute("SELECT bank_id FROM claims WHERE id=?", (ref,)).fetchone()
        if row is None or str(row["bank_id"]) != bank:
            raise FederationError("source_missing")
        return
    if source_type == "knowledge":
        row = conn.execute(
            "SELECT home_bank_id FROM tms_beliefs WHERE node_id=?",
            (ref,),
        ).fetchone()
        if row is None or not str(row["home_bank_id"] or "").strip():
            raise FederationError("ownership_unresolved")
        if str(row["home_bank_id"]) != bank:
            raise FederationError("source_missing")
        return
    head = conn.execute(
        """
        SELECT source_object_type FROM source_head
        WHERE source_bank_id=? AND source_object_ref=?
        """,
        (bank, ref),
    ).fetchone()
    if head is None or str(head["source_object_type"]) != source_type:
        raise FederationError("source_missing")


def _consumer_exists(conn: sqlite3.Connection, bank: str, instance_id: str) -> None:
    claim = conn.execute("SELECT bank_id FROM claims WHERE id=?", (instance_id,)).fetchone()
    if claim is not None:
        if str(claim["bank_id"]) != bank:
            raise FederationError("consumer_bank_mismatch")
        return
    belief = conn.execute(
        "SELECT home_bank_id FROM tms_beliefs WHERE node_id=?",
        (instance_id,),
    ).fetchone()
    if belief is not None and not str(belief["home_bank_id"] or "").strip():
        raise FederationError("ownership_unresolved")
    raise FederationError("consumer_missing")


def register_dependency(
    db: Any,
    *,
    agent_id: str,
    consumer_bank_id: str,
    consumer_instance_id: str,
    source_bank_id: str,
    source_object_ref: str,
    source_object_type: str,
    dependency_group_id: str,
    idempotency_key: str,
    role: str = "support",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    _refuse_production(db)
    if not idempotency_key:
        raise FederationError("idempotency_required")
    scope = "cbcc.dependency"
    with db.transaction() as conn:
        prior = conn.execute(
            "SELECT response_json FROM idempotency_keys WHERE key=? AND scope=?",
            (idempotency_key, scope),
        ).fetchone()
        if prior is not None:
            return _loads(prior["response_json"], {})
        write_grant = _require_grant(conn, agent_id, consumer_bank_id, "memory.write")
        _require_grant(conn, agent_id, source_bank_id, "memory.read")
        _consumer_exists(conn, consumer_bank_id, consumer_instance_id)
        _source_exists(conn, source_bank_id, source_object_ref, source_object_type)
        head = conn.execute(
            """
            SELECT revision, lifecycle, belief, event_sequence FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (source_bank_id, source_object_ref),
        ).fetchone()
        if head is None:
            raise FederationError("source_revision_missing")
        now = _now()
        dep_id = new_id("dep")
        meta = dict(metadata or {})
        meta["agent_id"] = agent_id
        meta["role"] = role if role in {"support", "contradict"} else "support"
        conn.execute(
            """
            INSERT INTO cross_bank_dependency(
              dependency_id, consumer_bank_id, consumer_instance_id, source_bank_id,
              source_object_ref, source_object_type, dependency_group_id, dependency_status,
              source_revision, grant_revision, last_evaluated_revision, created_at, updated_at,
              invalidated_at, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, NULL, ?, ?, NULL, ?)
            """,
            (
                dep_id,
                consumer_bank_id,
                consumer_instance_id,
                source_bank_id,
                source_object_ref,
                source_object_type,
                dependency_group_id,
                int(head["revision"]),
                int(write_grant["revision"] or 0),
                now,
                now,
                json.dumps(meta, ensure_ascii=False, sort_keys=True),
            ),
        )
        _emit(conn, "tms.dependency.created", {
            "dependency_id": dep_id,
            "consumer_bank_id": consumer_bank_id,
            "consumer_instance_id": consumer_instance_id,
            "source_bank_id": source_bank_id,
            "source_object_ref": source_object_ref,
            "source_object_type": source_object_type,
            "source_revision": int(head["revision"]),
            "grant_revision": int(write_grant["revision"] or 0),
            "lifecycle": str(head["lifecycle"]),
        })
        response = {"dependency_id": dep_id, "dependency_status": "ACTIVE"}
        conn.execute(
            """
            INSERT INTO idempotency_keys(key, scope, response_json, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (idempotency_key, scope, json.dumps(response, ensure_ascii=False), now),
        )
        return response


def get_dependency(db: Any, dependency_id: str, *, agent_id: str, admin: bool = False) -> dict[str, Any]:
    _refuse_production(db)
    conn = db.connect()
    row = conn.execute(
        "SELECT * FROM cross_bank_dependency WHERE dependency_id=?",
        (dependency_id,),
    ).fetchone()
    if row is None:
        raise FederationError("not_found")
    if not admin:
        try:
            _require_grant(conn, agent_id, str(row["consumer_bank_id"]), "memory.read")
        except FederationError:
            raise FederationError("not_found") from None
    return _dependency_view(row, admin=admin)


def _dependency_view(row: sqlite3.Row, *, admin: bool) -> dict[str, Any]:
    view = {
        "dependency_id": row["dependency_id"],
        "consumer_bank_id": row["consumer_bank_id"],
        "consumer_instance_id": row["consumer_instance_id"],
        "dependency_group_id": row["dependency_group_id"],
        "dependency_status": row["dependency_status"],
        "source_revision": int(row["source_revision"]),
        "grant_revision": int(row["grant_revision"]),
        "last_evaluated_revision": row["last_evaluated_revision"],
    }
    if admin:
        view["source_bank_id"] = row["source_bank_id"]
        view["source_object_ref"] = row["source_object_ref"]
        view["source_object_type"] = row["source_object_type"]
    return view


def publish_source(
    db: Any,
    *,
    source_bank_id: str,
    source_object_ref: str,
    source_object_type: str,
    revision: int,
    lifecycle: str,
    belief: str = "available",
    event_sequence: int | None = None,
    correlation_id: str | None = None,
    state_reason: str = "",
    expired_at: str = "",
) -> dict[str, Any]:
    """Record a source version and an outbox event. Does not touch consumer beliefs."""
    _refuse_production(db)
    if source_object_type not in SOURCE_TYPES:
        raise FederationError("source_type_rejected")
    if lifecycle not in {"active", "revoked", "expired", "retired", "unknown"}:
        raise FederationError("lifecycle_rejected")
    before = _belief_fingerprint(db)
    with db.transaction() as conn:
        prior = conn.execute(
            """
            SELECT revision FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (source_bank_id, source_object_ref),
        ).fetchone()
        conn.execute(
            """
            INSERT INTO source_head(
              source_bank_id, source_object_ref, source_object_type, revision, lifecycle, belief, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source_bank_id, source_object_ref) DO UPDATE SET
              source_object_type=excluded.source_object_type,
              revision=excluded.revision,
              lifecycle=excluded.lifecycle,
              belief=excluded.belief,
              updated_at=excluded.updated_at
            WHERE excluded.revision > source_head.revision
            """,
            (source_bank_id, source_object_ref, source_object_type, int(revision), lifecycle, belief, _now()),
        )
        stored = conn.execute(
            """
            SELECT revision FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (source_bank_id, source_object_ref),
        ).fetchone()
        accepted = stored is not None and (prior is None or int(stored["revision"]) > int(prior["revision"]))
        sequence = int(revision if event_sequence is None else event_sequence)
        if accepted:
            conn.execute(
                """
                UPDATE source_head SET event_sequence=?
                WHERE source_bank_id=? AND source_object_ref=? AND revision=?
                """,
                (sequence, source_bank_id, source_object_ref, int(revision)),
            )
        event_type = "tms.dependency.invalidated" if lifecycle in {"revoked", "expired", "retired"} else "tms.dependency.changed"
        payload = {
            "source_bank_id": source_bank_id,
            "source_object_ref": source_object_ref,
            "source_object_type": source_object_type,
            "source_revision": int(revision),
            "lifecycle": lifecycle,
            "belief": belief,
            "event_sequence": sequence,
            "schema_version": 1,
            "correlation_id": correlation_id or "",
        }
        if state_reason:
            if len(state_reason) > 64:
                raise FederationError("payload_secret")
            payload["state_reason"] = state_reason
        if expired_at:
            payload["expired_at"] = expired_at
        eid = _emit(conn, event_type, payload)
    after = _belief_fingerprint(db)
    if before != after:
        raise FederationError("source_wrote_belief")
    return {"event_id": eid, "source_revision": int(revision), "accepted": accepted}


def _belief_fingerprint(db: Any) -> list[tuple[str, str, str]]:
    conn = db.connect()
    return [
        (str(row["node_id"]), str(row["status"]), str(row["home_bank_id"] or ""))
        for row in conn.execute(
            "SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id"
        ).fetchall()
    ]


def _bank_lifecycle(conn: sqlite3.Connection, bank_id: str) -> str:
    row = conn.execute("SELECT metadata_json FROM memory_banks WHERE id=?", (bank_id,)).fetchone()
    if row is None:
        return "missing"
    meta = _loads(row["metadata_json"], {})
    return str(meta.get("bank_lifecycle") or "active")


def set_bank_lifecycle(db: Any, bank_id: str, lifecycle: str, *, reason: str = "") -> dict[str, Any]:
    """Suspend or restore a bank. This does not rewrite beliefs or revive grants."""
    _refuse_production(db)
    if lifecycle not in {"active", "suspended"}:
        raise FederationError("lifecycle_rejected")
    if len(reason) > 64:
        raise FederationError("payload_secret")
    before = _belief_fingerprint(db)
    with db.transaction() as conn:
        row = conn.execute("SELECT metadata_json FROM memory_banks WHERE id=?", (bank_id,)).fetchone()
        if row is None:
            raise FederationError("bank_missing")
        meta = _loads(row["metadata_json"], {})
        meta["bank_lifecycle"] = lifecycle
        meta["bank_lifecycle_reason"] = reason
        conn.execute(
            "UPDATE memory_banks SET metadata_json=?, updated_at=? WHERE id=?",
            (json.dumps(meta, ensure_ascii=False, sort_keys=True), _now(), bank_id),
        )
        _emit(conn, "tms.dependency.changed", {
            "source_bank_id": bank_id,
            "source_object_ref": bank_id,
            "source_object_type": "strategy",
            "source_revision": 1 if lifecycle == "suspended" else 2,
            "lifecycle": "unknown" if lifecycle == "suspended" else "active",
            "state_reason": reason or lifecycle,
        })
    if _belief_fingerprint(db) != before:
        raise FederationError("source_wrote_belief")
    return {"bank_id": bank_id, "bank_lifecycle": lifecycle}


def _status_for(head: sqlite3.Row | None, access_ok: bool, revision_gap: bool) -> str:
    if not access_ok:
        return "ACCESS_UNAVAILABLE"
    if head is None or revision_gap:
        return "STALE"
    lifecycle = str(head["lifecycle"])
    if lifecycle == "revoked":
        return "SOURCE_REVOKED"
    if lifecycle == "expired":
        return "SOURCE_EXPIRED"
    if lifecycle == "retired":
        return "RETIRED"
    if lifecycle == "active":
        return "ACTIVE"
    return "REVALIDATION_REQUIRED"


def _leaf_truth(status: str, head: sqlite3.Row | None, role: str) -> TruthValue:
    if status != "ACTIVE" or head is None:
        return TruthValue.UNKNOWN
    belief = str(head["belief"] or "")
    if role == "contradict":
        return TruthValue.TRUE if belief == "out" else TruthValue.UNKNOWN
    if belief in {"available", "in"}:
        return TruthValue.TRUE
    return TruthValue.UNKNOWN


def _recheck_grant(conn: sqlite3.Connection, agent_id: str, revision: int, bank: str) -> None:
    grant = _active_grant(conn, agent_id)
    if grant is None or int(grant["revision"] or 0) != int(revision) or bank not in _grant_banks(grant):
        raise FederationError("grant_revision_mismatch")


def _access_ok(conn: sqlite3.Connection, dep: sqlite3.Row) -> bool:
    meta = _loads(dep["metadata_json"], {})
    agent_id = str(meta.get("agent_id") or "")
    grant = _active_grant(conn, agent_id)
    if grant is None:
        return False
    banks = _grant_banks(grant)
    if str(dep["source_bank_id"]) not in banks or str(dep["consumer_bank_id"]) not in banks:
        return False
    return int(grant["revision"] or 0) == int(dep["grant_revision"] or 0)


def process_bank(
    db: Any,
    consumer_bank_id: str,
    *,
    budget_leaves: int = 64,
    timeout_ms: float = 1000,
    execution_id: str | None = None,
    execution_agent_id: str | None = None,
    execution_grant_revision: int | None = None,
    crash_at: str | None = None,
    collect_timing: bool = False,
) -> dict[str, Any]:
    _refuse_production(db)
    _phase("before_receive")
    if crash_at == "before_receive":
        _crash_point(crash_at, "before_receive")
    conn = db.connect()
    if _bank_lifecycle(conn, consumer_bank_id) == "suspended":
        return {"applied": [], "evaluations": [{"evaluation_status": "BLOCKED", "failure_reason": "bank_suspended"}]}
    events = conn.execute(
        """
        SELECT event_id, event_type, payload_json FROM events NOT INDEXED
        WHERE event_type IN (
          'tms.dependency.created', 'tms.dependency.changed', 'tms.dependency.invalidated',
          'tms.belief.recomputed', 'tms.belief.recompute_requested'
        )
        AND NOT EXISTS (
          SELECT 1 FROM federation_inbox
          WHERE federation_inbox.event_id = events.event_id
            AND federation_inbox.consumer_bank_id = ?
            AND federation_inbox.result IN ('APPLIED', 'IGNORED', 'BLOCKED')
        )
        AND (
          json_extract(payload_json, '$.consumer_bank_id') IS NULL
          OR json_extract(payload_json, '$.consumer_bank_id') = ?
        )
        ORDER BY recorded_at, event_id
        """,
        (consumer_bank_id, consumer_bank_id),
    ).fetchall()
    if crash_at == "after_receive":
        _crash_point(crash_at, "after_receive")
    applied: list[str] = []
    claims: set[str] = set()
    for event in events:
        payload = _loads(event["payload_json"], {})
        if any(key in payload for key in _SECRET_KEYS):
            _inbox(db, event["event_id"], consumer_bank_id, "payload_rejected")
            continue
        target = str(payload.get("consumer_bank_id") or "")
        if target and target != consumer_bank_id:
            _inbox(db, event["event_id"], consumer_bank_id, "other_consumer")
            continue
        if str(event["event_type"]).startswith("tms.belief.") and not target:
            _inbox(db, event["event_id"], consumer_bank_id, "unscoped_belief")
            continue
        if crash_at == "before_inbox":
            _crash_point(crash_at, "before_inbox")
        touched = _apply_event(
            db, consumer_bank_id, event["event_id"], payload,
            event_type=str(event["event_type"]), crash_at=crash_at,
        )
        if not target and not touched:
            owned = conn.execute(
                """
                SELECT 1 FROM cross_bank_dependency
                WHERE consumer_bank_id=? AND source_bank_id=? AND source_object_ref=?
                LIMIT 1
                """,
                (consumer_bank_id, str(payload.get("source_bank_id") or ""), str(payload.get("source_object_ref") or "")),
            ).fetchone()
            if owned is None:
                continue
        _phase("after_processing")
        _phase("after_dependency")
        applied.append(event["event_id"])
        claims.update(touched)
        if crash_at == "after_apply":
            _crash_point(crash_at, "after_apply")
    held = _blocked_claims(conn, consumer_bank_id)
    pending = conn.execute(
        """
        SELECT DISTINCT consumer_instance_id FROM cross_bank_dependency
        WHERE consumer_bank_id=?
          AND (last_evaluated_revision IS NULL OR last_evaluated_revision != source_revision)
        """,
        (consumer_bank_id,),
    ).fetchall()
    claims.update(str(row["consumer_instance_id"]) for row in pending if str(row["consumer_instance_id"]) not in held)
    for dep in conn.execute(
        "SELECT * FROM cross_bank_dependency WHERE consumer_bank_id=?",
        (consumer_bank_id,),
    ).fetchall():
        if str(dep["consumer_instance_id"]) in held:
            continue
        if str(dep["dependency_status"]) == "ACCESS_UNAVAILABLE":
            continue
        if not _access_ok(conn, dep):
            claims.add(str(dep["consumer_instance_id"]))
    results = []
    durations: list[float] = []
    nodes, truncated = _component(conn, claims, int(budget_leaves))
    use_component = _has_claim_edge(conn, nodes)
    if use_component and (truncated or int(budget_leaves) <= 0):
        for claim_id in sorted(claims):
            results.append(_record_failure(db, consumer_bank_id, claim_id, "budget_exceeded"))
            results[-1]["evaluation_status"] = "BUDGET_EXCEEDED"
            results[-1]["current_belief"] = None
    elif use_component:
        _phase("during_eval")
        results.extend(_evaluate_component(db, nodes, consumer_bank_id))
        _phase("after_claim")
    else:
        for claim_id in sorted(claims):
            started = time.perf_counter()
            try:
                _phase("during_eval")
                results.append(evaluate_claim(
                    db,
                    claim_id,
                    home_bank_id=consumer_bank_id,
                    reason="event",
                    expected_revision=None,
                    idempotency_key="auto:" + consumer_bank_id + ":" + claim_id + ":" + ",".join(applied),
                    budget_leaves=budget_leaves,
                    timeout_ms=timeout_ms,
                    wait_downstream=False,
                    execution_id=execution_id,
                    execution_agent_id=execution_agent_id,
                    execution_grant_revision=execution_grant_revision,
                    crash_at=crash_at,
                ))
                _phase("after_claim")
            except FederationError as exc:
                results.append(_record_failure(db, consumer_bank_id, claim_id, exc.code))
            if collect_timing:
                durations.append(time.perf_counter() - started)
    failed = any(item.get("evaluation_status") in {"FAILED", "BLOCKED", "BUDGET_EXCEEDED"} for item in results)
    if failed:
        status = "BLOCKED" if any(item.get("evaluation_status") == "BLOCKED" for item in results) else "RETRY_REQUIRED"
        if any(item.get("evaluation_status") == "BUDGET_EXCEEDED" for item in results):
            status = "FAILED"
        _mark_inbox(db, applied, consumer_bank_id, status)
    else:
        _phase("before_knowledge")
        _sync_knowledge(db, claims)
        _phase("before_applied")
        _mark_inbox(db, applied, consumer_bank_id, "APPLIED")
        _phase("after_commit")
        _phase("before_cache")
    return {"applied": applied, "evaluations": results, "durations": durations}


def process_banks(db: Any, banks: list[str], **kwargs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for bank in banks:
        try:
            out[bank] = process_bank(db, bank, **kwargs)
        except FederationError as exc:
            out[bank] = {"ok": False, "error": exc.code}
    return out


def _inbox(db: Any, event_id: str, consumer_bank_id: str, result: str) -> None:
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO federation_inbox(event_id, consumer_bank_id, result, processed_at)
            VALUES (?, ?, ?, ?)
            """,
            (event_id, consumer_bank_id, result, _now()),
        )


def _apply_event(
    db: Any,
    consumer_bank_id: str,
    event_id: str,
    payload: dict[str, Any],
    event_type: str = "",
    crash_at: str | None = None,
) -> set[str]:
    source_bank = str(payload.get("source_bank_id") or "")
    source_ref = str(payload.get("source_object_ref") or "")
    event_revision = int(payload.get("source_revision") or 0)
    bank_event = str(payload.get("source_object_type") or "") == "strategy" and source_ref == source_bank
    created_only = event_type == "tms.dependency.created"
    touched: set[str] = set()
    with db.transaction() as conn:
        if created_only:
            rows = conn.execute(
                """
                SELECT * FROM cross_bank_dependency
                WHERE consumer_bank_id=? AND dependency_id=?
                """,
                (consumer_bank_id, str(payload.get("dependency_id") or "")),
            ).fetchall()
        elif bank_event:
            rows = conn.execute(
                """
                SELECT * FROM cross_bank_dependency
                WHERE consumer_bank_id=? AND source_bank_id=?
                """,
                (consumer_bank_id, source_bank),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM cross_bank_dependency
                WHERE consumer_bank_id=? AND source_bank_id=? AND source_object_ref=?
                """,
                (consumer_bank_id, source_bank, source_ref),
            ).fetchall()
        for dep in rows:
            current = int(dep["source_revision"] or 0)
            if not bank_event and event_revision and event_revision < current:
                continue
            head = conn.execute(
                """
                SELECT revision, lifecycle, belief, event_sequence FROM source_head
                WHERE source_bank_id=? AND source_object_ref=?
                """,
                (dep["source_bank_id"], dep["source_object_ref"]),
            ).fetchone()
            if head is None:
                status = "STALE"
                head_revision = current
            else:
                status = _status_for(head, _access_ok(conn, dep), False)
                head_revision = int(head["revision"])
            sequence = int(payload.get("event_sequence") or 0)
            cursor = conn.execute(
                """
                SELECT last_sequence, last_revision FROM federation_cursor
                WHERE consumer_bank_id=? AND source_bank_id=? AND source_object_ref=?
                """,
                (consumer_bank_id, dep["source_bank_id"], dep["source_object_ref"]),
            ).fetchone()
            repair: dict[str, Any] = {}
            baseline = int(cursor["last_sequence"]) if cursor is not None else int(dep["source_revision"] or 0)
            observed = sequence or event_revision
            if observed and observed > baseline + 1:
                status = "STALE"
                if head is not None:
                    status = _status_for(head, _access_ok(conn, dep), False)
                    head_revision = int(head["revision"])
                    repair = {"gap": True, "saw_sequence": sequence, "adopted_revision": head_revision}
            if _bank_lifecycle(conn, str(dep["source_bank_id"])) == "suspended":
                status = "ACCESS_UNAVAILABLE"
            if (
                not repair
                and str(dep["dependency_status"]) == status
                and int(dep["source_revision"] or 0) == int(head_revision)
            ):
                continue
            adopted_sequence = int(head["event_sequence"] or 0) if head is not None and "event_sequence" in head.keys() else sequence
            if cursor is not None and adopted_sequence < int(cursor["last_sequence"]):
                adopted_sequence = int(cursor["last_sequence"])
            now = _now()
            conn.execute(
                """
                UPDATE cross_bank_dependency
                SET dependency_status=?, source_revision=?, updated_at=?,
                    invalidated_at=CASE WHEN ? IN ('SOURCE_REVOKED','SOURCE_EXPIRED','RETIRED') THEN ? ELSE invalidated_at END
                WHERE dependency_id=? AND source_revision <= ?
                """,
                (status, head_revision, now, status, now, dep["dependency_id"], head_revision),
            )
            touched.add(str(dep["consumer_instance_id"]))
            conn.execute(
                """
                INSERT INTO federation_cursor(
                  consumer_bank_id, source_bank_id, source_object_ref, last_sequence,
                  last_revision, repair_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(consumer_bank_id, source_bank_id, source_object_ref) DO UPDATE SET
                  last_sequence=excluded.last_sequence,
                  last_revision=excluded.last_revision,
                  repair_json=excluded.repair_json,
                  updated_at=excluded.updated_at
                WHERE excluded.last_sequence >= federation_cursor.last_sequence
                  AND excluded.last_revision >= federation_cursor.last_revision
                """,
                (
                    consumer_bank_id,
                    dep["source_bank_id"],
                    dep["source_object_ref"],
                    adopted_sequence,
                    head_revision,
                    json.dumps(repair, ensure_ascii=False),
                    now,
                ),
            )
        _crash_point(crash_at, "during_apply")
        conn.execute(
            """
            INSERT OR IGNORE INTO federation_inbox(event_id, consumer_bank_id, result, processed_at)
            VALUES (?, ?, ?, ?)
            """,
            (event_id, consumer_bank_id, "PROCESSING" if touched else "IGNORED", _now()),
        )
        _crash_point(crash_at, "after_inbox_before_commit")
    return touched


def evaluate_claim(
    db: Any,
    claim_id: str,
    *,
    home_bank_id: str,
    reason: str,
    expected_revision: int | None,
    idempotency_key: str,
    budget_leaves: int = 64,
    timeout_ms: float = 1000,
    wait_downstream: bool = False,
    trigger_event_id: str | None = None,
    execution_id: str | None = None,
    execution_agent_id: str | None = None,
    execution_grant_revision: int | None = None,
    crash_at: str | None = None,
) -> dict[str, Any]:
    _refuse_production(db)
    if wait_downstream:
        raise FederationError("downstream_wait_forbidden")
    if crash_at == "before_eval":
        _crash_point(crash_at, "before_eval")
    _hold("before_eval_txn")
    scope = "cbcc.evaluation"
    with db.transaction() as conn:
        prior = conn.execute(
            "SELECT response_json FROM idempotency_keys WHERE key=? AND scope=?",
            (idempotency_key, scope),
        ).fetchone()
        if prior is not None:
            return _loads(prior["response_json"], {})
        claim = conn.execute("SELECT bank_id FROM claims WHERE id=?", (claim_id,)).fetchone()
        if claim is None or str(claim["bank_id"]) != home_bank_id:
            raise FederationError("consumer_missing")
        _refresh_dependencies(conn, home_bank_id, claim_id)
        deps = conn.execute(
            """
            SELECT * FROM cross_bank_dependency
            WHERE consumer_bank_id=? AND consumer_instance_id=?
            ORDER BY dependency_group_id, dependency_id
            """,
            (home_bank_id, claim_id),
        ).fetchall()
        if any(_loads(dep["metadata_json"], {}).get("inject_failure") for dep in deps):
            raise FederationError("injected_failure")
        previous = conn.execute(
            "SELECT status FROM tms_beliefs WHERE node_id=? AND (home_bank_id IS NULL OR home_bank_id=?)",
            (claim_id, home_bank_id),
        ).fetchone()
        previous_belief = str(previous["status"]) if previous is not None else None
        if (
            reason == "event"
            and crash_at is None
            and int(budget_leaves) > 0
            and previous is not None
            and deps
            and all(
                dep["last_evaluated_revision"] is not None
                and int(dep["last_evaluated_revision"]) == int(dep["source_revision"])
                and _access_ok(conn, dep)
                for dep in deps
            )
        ):
            mapped = {"in": "IN", "out": "OUT", "unknown": "UNKNOWN"}.get(previous_belief, "UNKNOWN")
            response = {
                "evaluation_id": None,
                "evaluation_status": "COMPLETED",
                "current_belief": mapped,
                "revalidation_required": False,
                "reason": reason,
            }
            conn.execute(
                "INSERT INTO idempotency_keys(key, scope, response_json, created_at) VALUES (?, ?, ?, ?)",
                (idempotency_key, scope, json.dumps(response), _now()),
            )
            return response
        if _bank_lifecycle(conn, home_bank_id) == "suspended":
            return _finish_without_belief(
                conn, scope, idempotency_key, home_bank_id, claim_id, trigger_event_id,
                deps, previous_belief, "BLOCKED", "bank_suspended",
            )
        if len(deps) > int(budget_leaves) or float(timeout_ms) <= 0:
            return _finish_without_belief(
                conn, scope, idempotency_key, home_bank_id, claim_id, trigger_event_id,
                deps, previous_belief, "BUDGET_EXCEEDED", "",
            )
        computed, reasons = _recompute(deps, conn)
        if "budget_exceeded" in reasons:
            return _finish_without_belief(
                conn, scope, idempotency_key, home_bank_id, claim_id, trigger_event_id,
                deps, previous_belief, "BUDGET_EXCEEDED", "budget_exceeded",
            )
        public = {"in": "IN", "out": "OUT", "unknown": "UNKNOWN"}.get(computed, "UNKNOWN")
        _hold("inside_eval_txn")
        if execution_agent_id:
            _recheck_grant(conn, execution_agent_id, int(execution_grant_revision or 0), home_bank_id)
        _crash_point(crash_at, "during_eval")
        _write_consumer_belief(conn, home_bank_id, claim_id, computed)
        _crash_point(crash_at, "after_belief_before_commit")
        _write_local_leaf(conn, home_bank_id, claim_id, deps)
        now = _now()
        evaluation_id = new_id("eval")
        snapshot = [
            {"dependency_id": dep["dependency_id"], "dependency_status": dep["dependency_status"]}
            for dep in deps
        ]
        conn.execute(
            """
            INSERT INTO claim_evaluation_record(
              evaluation_id, consumer_bank_id, claim_instance_id, trigger_event_id,
              dependency_snapshot, source_revision_snapshot, grant_revision_snapshot,
              evaluation_status, previous_belief, computed_belief, failure_reason,
              retry_count, created_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'COMPLETED', ?, ?, '', 0, ?, ?)
            """,
            (
                evaluation_id, home_bank_id, claim_id, trigger_event_id,
                json.dumps(snapshot, ensure_ascii=False),
                json.dumps({dep["dependency_id"]: int(dep["source_revision"]) for dep in deps}),
                json.dumps({dep["dependency_id"]: int(dep["grant_revision"]) for dep in deps}),
                previous_belief, public, now, now,
            ),
        )
        conn.execute(
            """
            UPDATE cross_bank_dependency
            SET last_evaluated_revision=source_revision, dependency_status=CASE
              WHEN dependency_status='REVALIDATION_REQUIRED' THEN dependency_status ELSE dependency_status END,
              updated_at=?
            WHERE consumer_bank_id=? AND consumer_instance_id=?
            """,
            (now, home_bank_id, claim_id),
        )
        published = computed if computed in {"in", "out", "unknown"} else "unknown"
        lifecycle = "active" if computed == "in" else "unknown"
        conn.execute(
            """
            INSERT INTO source_head(
              source_bank_id, source_object_ref, source_object_type, revision, lifecycle, belief, updated_at
            ) VALUES (?, ?, 'claim', 1, ?, ?, ?)
            ON CONFLICT(source_bank_id, source_object_ref) DO UPDATE SET
              revision=source_head.revision+1,
              lifecycle=excluded.lifecycle,
              belief=excluded.belief,
              updated_at=excluded.updated_at
            """,
            (home_bank_id, claim_id, lifecycle, published, now),
        )
        head = conn.execute(
            "SELECT revision, lifecycle, belief, event_sequence FROM source_head WHERE source_bank_id=? AND source_object_ref=?",
            (home_bank_id, claim_id),
        ).fetchone()
        conn.execute(
            """
            UPDATE claim_evaluation_record
            SET execution_id=?, belief_revision=?
            WHERE evaluation_id=?
            """,
            (execution_id, int(head["revision"]), evaluation_id),
        )
        notify = {
            "source_bank_id": home_bank_id,
            "source_object_ref": claim_id,
            "source_object_type": "claim",
            "source_revision": int(head["revision"]),
            "lifecycle": str(head["lifecycle"]),
            "belief": published,
            "consumer_instance_id": claim_id,
            "evaluation_status": "COMPLETED",
        }
        revalidation = any(str(dep["dependency_status"]) != "ACTIVE" for dep in deps)
        if expected_revision is not None and any(int(dep["source_revision"]) != int(expected_revision) for dep in deps):
            revalidation = True
        response = {
            "evaluation_id": evaluation_id,
            "evaluation_status": "COMPLETED",
            "current_belief": public,
            "revalidation_required": revalidation,
            "reason": reason,
        }
        conn.execute(
            "INSERT INTO idempotency_keys(key, scope, response_json, created_at) VALUES (?, ?, ?, ?)",
            (idempotency_key, scope, json.dumps(response), now),
        )
    if crash_at == "before_notify":
        _crash_point(crash_at, "before_notify")
    with db.transaction() as conn:
        emitted = _emit_scoped_belief(conn, notify)
        _crash_point(crash_at, "after_outbox_before_commit")
        _mark_outbox_sent(conn, emitted)
    if crash_at == "after_commit_unconfirmed":
        _crash_point(crash_at, "after_commit_unconfirmed")
    return response


def _finish_without_belief(
    conn: sqlite3.Connection,
    scope: str,
    idempotency_key: str,
    home_bank_id: str,
    claim_id: str,
    trigger_event_id: str | None,
    deps: list[sqlite3.Row],
    previous_belief: str | None,
    status: str,
    failure: str,
) -> dict[str, Any]:
    now = _now()
    evaluation_id = new_id("eval")
    conn.execute(
        """
        INSERT INTO claim_evaluation_record(
          evaluation_id, consumer_bank_id, claim_instance_id, trigger_event_id,
          dependency_snapshot, source_revision_snapshot, grant_revision_snapshot,
          evaluation_status, previous_belief, computed_belief, failure_reason,
          retry_count, created_at, completed_at
        ) VALUES (?, ?, ?, ?, '[]', '{}', '{}', ?, ?, NULL, ?, 0, ?, ?)
        """,
        (evaluation_id, home_bank_id, claim_id, trigger_event_id, status, previous_belief, failure, now, now),
    )
    _emit(conn, "tms.evaluation.failed", {
        "consumer_bank_id": home_bank_id,
        "consumer_instance_id": claim_id,
        "evaluation_status": status,
        "source_bank_id": home_bank_id,
        "source_object_ref": claim_id,
        "source_object_type": "claim",
        "source_revision": 0,
    })
    response = {
        "evaluation_id": evaluation_id,
        "evaluation_status": status,
        "current_belief": previous_belief,
        "revalidation_required": True,
        "retry_available": True,
    }
    conn.execute(
        "INSERT INTO idempotency_keys(key, scope, response_json, created_at) VALUES (?, ?, ?, ?)",
        (idempotency_key, scope, json.dumps(response), now),
    )
    _ = deps
    return response


def _refresh_dependencies(conn: sqlite3.Connection, bank: str, claim_id: str) -> None:
    rows = conn.execute(
        """
        SELECT * FROM cross_bank_dependency
        WHERE consumer_bank_id=? AND consumer_instance_id=?
        """,
        (bank, claim_id),
    ).fetchall()
    now = _now()
    for dep in rows:
        head = conn.execute(
            """
            SELECT revision, lifecycle, belief, event_sequence FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (dep["source_bank_id"], dep["source_object_ref"]),
        ).fetchone()
        status = _status_for(head, _access_ok(conn, dep), False)
        if _bank_lifecycle(conn, str(dep["source_bank_id"])) == "suspended":
            status = "ACCESS_UNAVAILABLE"
        revision = int(head["revision"]) if head is not None else int(dep["source_revision"])
        conn.execute(
            """
            UPDATE cross_bank_dependency
            SET dependency_status=?, source_revision=?, updated_at=?
            WHERE dependency_id=?
            """,
            (status, revision, now, dep["dependency_id"]),
        )


def _record_failure(db: Any, bank: str, claim_id: str, code: str) -> dict[str, Any]:
    now = _now()
    evaluation_id = new_id("eval")
    with db.transaction() as conn:
        prior = conn.execute(
            """
            SELECT COUNT(*) AS n FROM claim_evaluation_record
            WHERE consumer_bank_id=? AND claim_instance_id=? AND evaluation_status='FAILED'
            """,
            (bank, claim_id),
        ).fetchone()
        retries = int(prior["n"] or 0)
        status = "BLOCKED" if retries + 1 >= _MAX_RETRIES else "FAILED"
        conn.execute(
            """
            INSERT INTO claim_evaluation_record(
              evaluation_id, consumer_bank_id, claim_instance_id, trigger_event_id,
              dependency_snapshot, source_revision_snapshot, grant_revision_snapshot,
              evaluation_status, previous_belief, computed_belief, failure_reason,
              retry_count, created_at, completed_at
            ) VALUES (?, ?, ?, NULL, '[]', '{}', '{}', ?, NULL, NULL, ?, ?, ?, ?)
            """,
            (evaluation_id, bank, claim_id, status, code, retries + 1, now, now),
        )
    return {
        "evaluation_id": evaluation_id,
        "evaluation_status": status,
        "current_belief": None,
        "revalidation_required": True,
        "failure_reason": code,
    }


def _recompute(deps: list[sqlite3.Row], conn: sqlite3.Connection) -> tuple[str, list[str]]:
    engine = TruthMaintenanceEngine(max_nodes=max(64, len(deps) + 2))
    groups: dict[str, list[sqlite3.Row]] = {}
    for dep in deps:
        if str(dep["dependency_status"]) == "RETIRED":
            continue
        groups.setdefault(str(dep["dependency_group_id"]), []).append(dep)
    claim_id = str(deps[0]["consumer_instance_id"]) if deps else ""
    if not groups or not claim_id:
        return "UNKNOWN", ["insufficient_support"]
    for group_id, members in groups.items():
        role = "support"
        premises: list[str] = []
        for dep in members:
            meta = _loads(dep["metadata_json"], {})
            if str(meta.get("inject_failure") or "") in {"1", "true"}:
                raise FederationError("injected_failure")
            if str(meta.get("role") or "support") == "contradict":
                role = "contradict"
            head = conn.execute(
                """
                SELECT revision, lifecycle, belief, event_sequence FROM source_head
                WHERE source_bank_id=? AND source_object_ref=?
                """,
                (dep["source_bank_id"], dep["source_object_ref"]),
            ).fetchone()
            truth = _leaf_truth(str(dep["dependency_status"]), head, str(meta.get("role") or "support"))
            engine.set_premise_truth(str(dep["dependency_id"]), truth)
            premises.append(str(dep["dependency_id"]))
        if premises:
            engine.add_justification(claim_id, premises, kind=role, reason=group_id)
    result = engine.propagate([claim_id], max_nodes=len(deps) + 2)
    if result.budget_exhausted:
        return "unknown", ["budget_exceeded"]
    status = engine.belief(claim_id).status.value
    if status not in {"in", "out", "unknown"}:
        return "unknown", ["evaluation_failed"]
    return status, list(result.reason_codes)


def _write_consumer_belief(conn: sqlite3.Connection, bank: str, claim_id: str, status: str) -> None:
    current = conn.execute(
        "SELECT home_bank_id FROM tms_beliefs WHERE node_id=?",
        (claim_id,),
    ).fetchone()
    if current is not None and str(current["home_bank_id"] or "") not in {"", bank}:
        raise FederationError("cross_bank_belief_write")
    now = _now()
    instance = new_id("belief")
    conn.execute(
        """
        INSERT INTO tms_beliefs(node_id, status, reason_codes_json, updated_at, home_bank_id, belief_instance_id)
        VALUES (?, ?, '[]', ?, ?, ?)
        ON CONFLICT(node_id) DO UPDATE SET
          status=excluded.status,
          updated_at=excluded.updated_at,
          home_bank_id=COALESCE(tms_beliefs.home_bank_id, excluded.home_bank_id),
          belief_instance_id=COALESCE(tms_beliefs.belief_instance_id, excluded.belief_instance_id)
        WHERE COALESCE(tms_beliefs.home_bank_id, excluded.home_bank_id)=excluded.home_bank_id
        """,
        (claim_id, status, now, bank, instance),
    )


def _write_local_leaf(conn: sqlite3.Connection, bank: str, claim_id: str, deps: list[sqlite3.Row]) -> None:
    premises = [str(dep["dependency_id"]) for dep in deps if str(dep["dependency_status"]) != "RETIRED"]
    foreign = {str(dep["source_object_ref"]) for dep in deps}
    if any(premise in foreign for premise in premises):
        raise FederationError("foreign_premise")
    now = _now()
    conn.execute(
        """
        INSERT INTO tms_justifications(
          id, conclusion_id, premises_json, kind, valid, reason, actor, policy_version,
          metadata_json, created_at, updated_at, home_bank_id
        ) VALUES (?, ?, ?, 'support', 1, 'cbcc-leaf', 'cbcc', 'tms.v1', '{}', ?, ?, ?)
        """,
        (new_id("jst"), claim_id, json.dumps(premises), now, now, bank),
    )


def get_evaluation(db: Any, evaluation_id: str, *, agent_id: str, admin: bool = False) -> dict[str, Any]:
    _refuse_production(db)
    conn = db.connect()
    row = conn.execute(
        "SELECT * FROM claim_evaluation_record WHERE evaluation_id=?",
        (evaluation_id,),
    ).fetchone()
    if row is None:
        raise FederationError("not_found")
    if not admin:
        try:
            _require_grant(conn, agent_id, str(row["consumer_bank_id"]), "memory.read")
        except FederationError:
            raise FederationError("not_found") from None
    view = {
        "evaluation_id": row["evaluation_id"],
        "evaluation_status": row["evaluation_status"],
        "current_belief": row["computed_belief"],
        "failure_reason": row["failure_reason"] if admin or row["failure_reason"] in {"", "budget_exceeded"} else "failed",
        "revalidation_required": row["evaluation_status"] != "COMPLETED",
        "historical_record": True,
        "current_authority": False,
    }
    if admin:
        view["dependency_snapshot"] = row["dependency_snapshot"]
        view["retry_count"] = int(row["retry_count"])
    return view


def impact_preview(db: Any, *, agent_id: str, source_bank_id: str, source_object_ref: str) -> dict[str, Any]:
    _refuse_production(db)
    conn = db.connect()
    try:
        _require_grant(conn, agent_id, source_bank_id, "memory.read")
    except FederationError:
        raise FederationError("not_found") from None
    seen: set[str] = set()
    frontier = [(source_bank_id, source_object_ref)]
    levels = 0
    consumers = 0
    while frontier:
        levels += 1
        nxt: list[tuple[str, str]] = []
        for bank, ref in frontier:
            rows = conn.execute(
                """
                SELECT consumer_bank_id, consumer_instance_id FROM cross_bank_dependency
                WHERE source_bank_id=? AND source_object_ref=?
                """,
                (bank, ref),
            ).fetchall()
            for row in rows:
                key = str(row["consumer_bank_id"]) + ":" + str(row["consumer_instance_id"])
                if key in seen:
                    continue
                seen.add(key)
                consumers += 1
                nxt.append((str(row["consumer_bank_id"]), str(row["consumer_instance_id"])))
        frontier = nxt
        if levels > 8:
            break
    return {
        "affected_consumers": consumers,
        "dependency_levels": levels - 1 if consumers else 0,
        "estimated_evaluations": consumers,
    }


def resume_evaluations(db: Any, consumer_bank_id: str) -> dict[str, Any]:
    """Finish QUEUED or RUNNING rows left by a stopped worker."""
    _refuse_production(db)
    conn = db.connect()
    rows = conn.execute(
        """
        SELECT evaluation_id, claim_instance_id FROM claim_evaluation_record
        WHERE consumer_bank_id=? AND evaluation_status IN ('QUEUED', 'RUNNING')
        ORDER BY created_at
        """,
        (consumer_bank_id,),
    ).fetchall()
    done = []
    for row in rows:
        result = evaluate_claim(
            db,
            str(row["claim_instance_id"]),
            home_bank_id=consumer_bank_id,
            reason="resume",
            expected_revision=None,
            idempotency_key="resume:" + str(row["evaluation_id"]),
        )
        with db.transaction() as tx:
            tx.execute(
                """
                UPDATE claim_evaluation_record
                SET evaluation_status='COMPLETED', computed_belief=?, completed_at=?, failure_reason=''
                WHERE evaluation_id=? AND evaluation_status IN ('QUEUED', 'RUNNING')
                """,
                (result.get("current_belief"), _now(), row["evaluation_id"]),
            )
        done.append(str(row["evaluation_id"]))
    return {"resumed": done}


def record_interrupted(db: Any, *, consumer_bank_id: str, claim_instance_id: str) -> str:
    _refuse_production(db)
    evaluation_id = new_id("eval")
    now = _now()
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO claim_evaluation_record(
              evaluation_id, consumer_bank_id, claim_instance_id, trigger_event_id,
              dependency_snapshot, source_revision_snapshot, grant_revision_snapshot,
              evaluation_status, previous_belief, computed_belief, failure_reason,
              retry_count, created_at, completed_at
            ) VALUES (?, ?, ?, NULL, '[]', '{}', '{}', 'RUNNING', NULL, NULL, '', 0, ?, NULL)
            """,
            (evaluation_id, consumer_bank_id, claim_instance_id, now),
        )
    return evaluation_id


def _belief_notice_exists(conn: sqlite3.Connection, claim_id: str, revision: int) -> bool:
    row = conn.execute(
        """
        SELECT 1 AS present FROM events
        WHERE event_type='tms.belief.recomputed'
          AND json_extract(payload_json, '$.consumer_instance_id') = ?
          AND CAST(json_extract(payload_json, '$.source_revision') AS INTEGER) = ?
        LIMIT 1
        """,
        (claim_id, int(revision)),
    ).fetchone()
    return row is not None


def _mark_belief_notice_sent(conn: sqlite3.Connection, claim_id: str, revision: int) -> None:
    conn.execute(
        """
        UPDATE outbox SET status='sent', updated_at=?
        WHERE status='pending'
          AND event_id IN (
            SELECT event_id FROM events
            WHERE event_type='tms.belief.recomputed'
              AND json_extract(payload_json, '$.consumer_instance_id') = ?
              AND CAST(json_extract(payload_json, '$.source_revision') AS INTEGER) = ?
          )
        """,
        (_now(), claim_id, int(revision)),
    )


def classify_evaluation(db: Any, *, home_bank_id: str, claim_id: str, idempotency_key: str) -> dict[str, Any]:
    """Read durable rows. Do not infer a rollback from a missing caller response."""
    _refuse_production(db)
    conn = db.connect()
    belief = conn.execute(
        "SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?",
        (claim_id,),
    ).fetchone()
    key = conn.execute(
        "SELECT 1 AS present FROM idempotency_keys WHERE key=? AND scope='cbcc.evaluation'",
        (idempotency_key,),
    ).fetchone()
    home_ok = belief is not None and str(belief["home_bank_id"] or "") == home_bank_id
    if home_ok and key is not None:
        state = "COMMITTED"
    elif belief is None and key is None:
        state = "NOT_COMMITTED"
    else:
        state = "COMMIT_UNKNOWN"
    return {
        "state": state,
        "belief": None if belief is None else str(belief["status"]),
        "home_bank_id": None if belief is None else str(belief["home_bank_id"] or ""),
    }


def resume_if_uncommitted(db: Any, claim_id: str, **kwargs: Any) -> dict[str, Any]:
    """Retry only when both the belief and the idempotency key are absent."""
    home = str(kwargs["home_bank_id"])
    key = str(kwargs["idempotency_key"])
    current = classify_evaluation(db, home_bank_id=home, claim_id=claim_id, idempotency_key=key)
    if current["state"] != "NOT_COMMITTED":
        return {"state": current["state"], "retried": False, "belief": current["belief"]}
    result = evaluate_claim(db, claim_id, **kwargs)
    return {"state": "COMMITTED", "retried": True, "result": result}


def flush_notifications(db: Any, consumer_bank_id: str) -> dict[str, Any]:
    """Publish claim revisions that committed before their outbox row was written."""
    _refuse_production(db)
    sent = []
    conn = db.connect()
    rows = conn.execute(
        """
        SELECT claim_instance_id, belief_revision FROM claim_evaluation_record
        WHERE consumer_bank_id=? AND evaluation_status='COMPLETED' AND belief_revision IS NOT NULL
        """,
        (consumer_bank_id,),
    ).fetchall()
    for row in rows:
        claim_id = str(row["claim_instance_id"])
        revision = int(row["belief_revision"])
        head = conn.execute(
            """
            SELECT lifecycle, belief FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (consumer_bank_id, claim_id),
        ).fetchone()
        with db.transaction() as tx:
            if _belief_notice_exists(tx, claim_id, revision):
                _mark_belief_notice_sent(tx, claim_id, revision)
                continue
            if head is None:
                continue
            emitted = _emit_scoped_belief(tx, {
                "source_bank_id": consumer_bank_id,
                "source_object_ref": claim_id,
                "source_object_type": "claim",
                "source_revision": revision,
                "lifecycle": str(head["lifecycle"]),
                "belief": str(head["belief"]),
                "consumer_instance_id": claim_id,
                "evaluation_status": "COMPLETED",
            })
            _mark_outbox_sent(tx, emitted)
            sent.append(claim_id)
    return {"sent": sent}


def propagate_hops(db: Any, banks: list[str], *, max_depth: int = 8, max_claims: int = 1000) -> dict[str, Any]:
    """Recompute each consumer from its own proof. Stop without writing once the budget is spent."""
    _refuse_production(db)
    used = 0
    hops = []
    for depth, bank in enumerate(banks, start=1):
        if depth > max_depth or used >= max_claims:
            hops.append({"bank": bank, "evaluation_status": "BUDGET_EXCEEDED", "wrote_belief": False})
            continue
        result = process_bank(db, bank, budget_leaves=max_claims)
        count = len(result.get("evaluations") or [])
        used += count
        hops.append({"bank": bank, "evaluations": count, "wrote_belief": True})
    return {"hops": hops, "claims": used}


def _blocked_claims(conn: sqlite3.Connection, consumer_bank_id: str) -> set[str]:
    """A BLOCKED inbox is a human boundary. Ordinary pending scans do not cross it."""
    held: set[str] = set()
    rows = conn.execute(
        """
        SELECT consumer_instance_id, source_object_ref
        FROM cross_bank_dependency
        WHERE consumer_bank_id=?
        """,
        (consumer_bank_id,),
    ).fetchall()
    for row in rows:
        inbox = conn.execute(
            """
            SELECT result FROM federation_inbox
            JOIN events ON events.event_id = federation_inbox.event_id
            WHERE federation_inbox.consumer_bank_id=?
              AND json_extract(events.payload_json, '$.source_object_ref')=?
            ORDER BY federation_inbox.processed_at DESC, federation_inbox.event_id DESC
            LIMIT 1
            """,
            (consumer_bank_id, row["source_object_ref"]),
        ).fetchone()
        if inbox is not None and str(inbox["result"]) == "BLOCKED":
            held.add(str(row["consumer_instance_id"]))
    return held


def _audit_operator(conn: sqlite3.Connection, operator_id: str, decision: str, detail: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT INTO agent_audit(id, agent_id, action, resource, decision, detail_json, created_at)
        VALUES (?, ?, 'cbcc.reprocess', ?, ?, ?, ?)
        """,
        (
            new_id("audit"),
            operator_id,
            str(detail.get("consumer_bank_id") or ""),
            decision,
            json.dumps(detail, ensure_ascii=False, sort_keys=True),
            _now(),
        ),
    )


def release_blocked_event(
    db: Any,
    *,
    operator_id: str,
    consumer_bank_id: str,
    event_id: str,
    reason: str,
    expected_processed_at: str,
    expected_source_revision: int,
    decision: Any,
) -> dict[str, Any]:
    """Move BLOCKED to RETRY_REQUIRED. This does not write a claim belief."""
    _refuse_production(db)
    from cognitive_memory.storage.trust_client_api import TRUSTED

    detail = {
        "operator_id": operator_id,
        "consumer_bank_id": consumer_bank_id,
        "event_id": event_id,
        "reason": reason,
        "expected_processed_at": expected_processed_at,
        "expected_source_revision": int(expected_source_revision),
    }
    if not str(reason or "").strip():
        detail["failure"] = "reason_required"
        with db.transaction() as conn:
            _audit_operator(conn, operator_id, "deny", detail)
        raise FederationError("reason_required")
    if decision is None or not getattr(decision, "allowed", False) or getattr(decision, "status", "") != TRUSTED:
        with db.transaction() as conn:
            detail["failure"] = "trust_refused"
            _audit_operator(conn, operator_id, "deny", detail)
        raise FederationError("trust_refused")
    before = _belief_fingerprint(db)
    outcome: dict[str, Any] = {}
    failure = ""
    with db.transaction() as conn:
        try:
            _require_grant(conn, operator_id, consumer_bank_id, "memory.write")
        except FederationError as exc:
            failure = exc.code
        event = conn.execute("SELECT payload_json FROM events WHERE event_id=?", (event_id,)).fetchone()
        inbox = conn.execute(
            "SELECT result, processed_at FROM federation_inbox WHERE event_id=? AND consumer_bank_id=?",
            (event_id, consumer_bank_id),
        ).fetchone()
        if not failure and (event is None or inbox is None):
            failure = "event_not_found"
        payload = _loads(event["payload_json"], {}) if event is not None else {}
        if not failure and int(payload.get("source_revision") or 0) != int(expected_source_revision):
            failure = "stale_revision"
            detail["source_revision"] = int(payload.get("source_revision") or 0)
        current = "" if inbox is None else str(inbox["result"])
        if not failure and current == "APPLIED":
            failure = "already_applied"
        if not failure and current == "RETRY_REQUIRED" and str(inbox["processed_at"]) != str(expected_processed_at):
            failure = "conflict"
        if not failure and current not in {"RETRY_REQUIRED", "BLOCKED"}:
            failure = "conflict"
        if not failure and current == "BLOCKED" and str(inbox["processed_at"]) != str(expected_processed_at):
            failure = "conflict"
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        if failure:
            detail["failure"] = failure
            detail["previous_result"] = current
            _audit_operator(conn, operator_id, "deny", detail)
        elif current == "RETRY_REQUIRED":
            detail["previous_result"] = current
            detail["result"] = current
            _audit_operator(conn, operator_id, "idempotent", detail)
            outcome = {"previous_result": current, "result": current, "processed_at": str(inbox["processed_at"]), "idempotent": True}
        else:
            updated = conn.execute(
                """
                UPDATE federation_inbox
                SET result='RETRY_REQUIRED', processed_at=?
                WHERE event_id=? AND consumer_bank_id=? AND result='BLOCKED' AND processed_at=?
                """,
                (now, event_id, consumer_bank_id, expected_processed_at),
            )
            if int(updated.rowcount or 0) != 1:
                failure = "conflict"
                detail["failure"] = failure
                _audit_operator(conn, operator_id, "deny", detail)
            else:
                detail["previous_result"] = "BLOCKED"
                detail["result"] = "RETRY_REQUIRED"
                _audit_operator(conn, operator_id, "allow", detail)
                outcome = {"previous_result": "BLOCKED", "result": "RETRY_REQUIRED", "processed_at": now, "idempotent": False}
    if failure:
        raise FederationError(failure)
    if _belief_fingerprint(db) != before:
        raise FederationError("reprocess_wrote_belief")
    return outcome


def _mark_inbox(db: Any, event_ids: list[str], consumer_bank_id: str, result: str) -> None:
    if not event_ids:
        return
    with db.transaction() as conn:
        for event_id in event_ids:
            conn.execute(
                """
                INSERT INTO federation_inbox(event_id, consumer_bank_id, result, processed_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(event_id, consumer_bank_id) DO UPDATE SET
                  result=excluded.result,
                  processed_at=excluded.processed_at
                WHERE federation_inbox.result != 'APPLIED'
                """,
                (event_id, consumer_bank_id, result, _now()),
            )


def _component(conn: sqlite3.Connection, seeds: set[str], budget: int) -> tuple[list[str], bool]:
    seen: list[str] = []
    known: set[str] = set()
    stack = [str(item) for item in seeds if str(item)]
    truncated = False
    while stack:
        node = stack.pop()
        if node in known:
            continue
        if len(known) >= max(int(budget), 0):
            truncated = True
            break
        if conn.execute("SELECT 1 FROM claims WHERE id=?", (node,)).fetchone() is None:
            continue
        known.add(node)
        seen.append(node)
        rows = conn.execute(
            """
            SELECT * FROM cross_bank_dependency
            WHERE source_object_type='claim' AND (consumer_instance_id=? OR source_object_ref=?)
            """,
            (node, node),
        ).fetchall()
        for row in rows:
            if not _access_ok(conn, row):
                continue
            stack.append(str(row["consumer_instance_id"]))
            stack.append(str(row["source_object_ref"]))
    return seen, truncated


def _has_claim_edge(conn: sqlite3.Connection, nodes: list[str]) -> bool:
    for node in nodes:
        row = conn.execute(
            """
            SELECT 1 FROM cross_bank_dependency
            WHERE consumer_instance_id=? AND source_object_type='claim'
            LIMIT 1
            """,
            (node,),
        ).fetchone()
        if row is not None:
            return True
    return False


def _evaluate_component(db: Any, nodes: list[str], home_bank: str) -> list[dict[str, Any]]:
    """Load claim-to-claim edges into the existing engine. Do not default the component to in."""
    conn = db.connect()
    engine = TruthMaintenanceEngine(max_nodes=max(8, len(nodes) * 4))
    leaves: list[str] = []
    node_set = set(nodes)
    for claim_id in nodes:
        deps = conn.execute(
            """
            SELECT * FROM cross_bank_dependency
            WHERE consumer_instance_id=?
            ORDER BY dependency_group_id, dependency_id
            """,
            (claim_id,),
        ).fetchall()
        groups: dict[str, list[sqlite3.Row]] = {}
        for dep in deps:
            groups.setdefault(str(dep["dependency_group_id"]), []).append(dep)
        for group_id, members in groups.items():
            role = "support"
            premises: list[str] = []
            for dep in members:
                meta = _loads(dep["metadata_json"], {})
                if str(meta.get("role") or "support") == "contradict":
                    role = "contradict"
                if str(dep["source_object_type"]) == "claim" and str(dep["source_object_ref"]) in node_set:
                    premises.append(str(dep["source_object_ref"]))
                    continue
                head = conn.execute(
                    """
                    SELECT revision, lifecycle, belief, event_sequence FROM source_head
                    WHERE source_bank_id=? AND source_object_ref=?
                    """,
                    (dep["source_bank_id"], dep["source_object_ref"]),
                ).fetchone()
                truth = TruthValue.UNKNOWN
                if _access_ok(conn, dep):
                    truth = _leaf_truth(str(dep["dependency_status"]), head, str(meta.get("role") or "support"))
                engine.set_premise_truth(str(dep["dependency_id"]), truth)
                premises.append(str(dep["dependency_id"]))
                leaves.append(str(dep["dependency_id"]))
            if premises:
                engine.add_justification(claim_id, premises, kind=role, reason=group_id)
    for _ in range(len(nodes) + 1):
        changed = False
        for claim_id in nodes:
            old = engine._belief.get(claim_id)
            new = engine._recompute_node(claim_id)
            engine._belief[claim_id] = new
            changed = changed or old is not new
        if not changed:
            break
    propagated = engine.propagate([])
    if propagated.budget_exhausted:
        return [{"evaluation_status": "BUDGET_EXCEEDED", "current_belief": None, "claim_id": claim_id} for claim_id in nodes]
    results = []
    now = _now()
    for claim_id in nodes:
        status = engine.belief(claim_id).status.value
        if status not in {"in", "out", "unknown"}:
            status = "unknown"
        home = conn.execute("SELECT bank_id FROM claims WHERE id=?", (claim_id,)).fetchone()
        if home is None or str(home["bank_id"]) != home_bank:
            continue
        with db.transaction() as tx:
            _write_consumer_belief(tx, str(home["bank_id"]), claim_id, status)
            tx.execute(
                """
                UPDATE cross_bank_dependency
                SET last_evaluated_revision=source_revision, updated_at=?
                WHERE consumer_instance_id=?
                """,
                (now, claim_id),
            )
            published = status if status in {"in", "out", "unknown"} else "unknown"
            lifecycle = "active" if status == "in" else "unknown"
            prior_head = tx.execute(
                """
                SELECT lifecycle, belief FROM source_head
                WHERE source_bank_id=? AND source_object_ref=?
                """,
                (str(home["bank_id"]), claim_id),
            ).fetchone()
            unchanged = (
                prior_head is not None
                and str(prior_head["belief"]) == published
                and str(prior_head["lifecycle"]) == lifecycle
            )
            if not unchanged:
                tx.execute(
                    """
                    INSERT INTO source_head(
                      source_bank_id, source_object_ref, source_object_type, revision, lifecycle, belief, updated_at
                    ) VALUES (?, ?, 'claim', 1, ?, ?, ?)
                    ON CONFLICT(source_bank_id, source_object_ref) DO UPDATE SET
                      revision=source_head.revision+1,
                      lifecycle=excluded.lifecycle,
                      belief=excluded.belief,
                      updated_at=excluded.updated_at
                    """,
                    (str(home["bank_id"]), claim_id, lifecycle, published, now),
                )
            head = tx.execute(
                """
                SELECT revision, lifecycle, belief FROM source_head
                WHERE source_bank_id=? AND source_object_ref=?
                """,
                (str(home["bank_id"]), claim_id),
            ).fetchone()
            if not unchanged:
                _emit_scoped_belief(tx, {
                    "source_bank_id": str(home["bank_id"]),
                    "source_object_ref": claim_id,
                    "source_object_type": "claim",
                    "source_revision": int(head["revision"]),
                    "lifecycle": str(head["lifecycle"]),
                    "belief": published,
                    "consumer_instance_id": claim_id,
                    "evaluation_status": "COMPLETED",
                })
        public = {"in": "IN", "out": "OUT", "unknown": "UNKNOWN"}[status]
        results.append({
            "evaluation_status": "COMPLETED",
            "current_belief": public,
            "claim_id": claim_id,
            "scc_unknown": claim_id in propagated.scc_unknown,
            "reason_codes": list(propagated.reason_codes),
        })
    return results


def _sync_knowledge(db: Any, claim_ids: set[str]) -> None:
    conn = db.connect()
    for claim_id in claim_ids:
        belief = conn.execute("SELECT status FROM tms_beliefs WHERE node_id=?", (claim_id,)).fetchone()
        status = str(belief["status"]) if belief is not None else "unknown"
        target = "validated" if status == "in" else "proposed"
        reason = {"in": "tms_in", "out": "tms_out"}.get(status, "tms_unknown")
        rows = conn.execute("SELECT id, claim_ids_json, validation_json FROM knowledge_nodes").fetchall()
        for row in rows:
            try:
                cited = json.loads(row["claim_ids_json"] or "[]")
            except json.JSONDecodeError:
                cited = []
            if claim_id not in cited:
                continue
            try:
                validation = json.loads(row["validation_json"] or "{}")
            except json.JSONDecodeError:
                validation = {}
            if not isinstance(validation, dict):
                validation = {}
            validation["needs_revalidation"] = status != "in"
            validation["tms_status"] = status
            validation["revalidation_reason"] = reason
            with db.transaction() as tx:
                tx.execute(
                    """
                    UPDATE knowledge_nodes
                    SET status=?, validation_json=?, updated_at=?, version=version+1
                    WHERE id=? AND status!='active'
                    """,
                    (target, json.dumps(validation, ensure_ascii=False, sort_keys=True), _now(), row["id"]),
                )


def _governed_claim_verified(db: Any, conn: sqlite3.Connection, bank: str, claim_id: str) -> bool:
    """Recheck the governing record and its evidence at read time."""
    from datetime import datetime, timezone
    from cognitive_memory.verification.assessment import POLICY_VERSION, assess_evidence

    claim = conn.execute(
        "SELECT bank_id, lifecycle, verification_status, version, scope_json, redirects_to, "
        "validity_from, validity_to, expired_at FROM claims WHERE id=?",
        (claim_id,),
    ).fetchone()
    if (claim is None or str(claim["bank_id"]) != bank
            or str(claim["lifecycle"]) != "verified"
            or str(claim["verification_status"]) != "verified"
            or claim["redirects_to"]):
        return False
    now = datetime.now(timezone.utc)
    for field, is_start in (("validity_from", True), ("validity_to", False), ("expired_at", False)):
        raw = claim[field]
        if raw:
            try:
                moment = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
                if moment.tzinfo is None or (now < moment if is_start else now >= moment):
                    return False
            except (TypeError, ValueError):
                return False
    record = conn.execute(
        "SELECT status, evidence_refs_json, expired_at, detail_json FROM verification_records "
        "WHERE claim_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (claim_id,),
    ).fetchone()
    if record is None or str(record["status"]) != "verified":
        return False
    if record["expired_at"]:
        try:
            expiry = datetime.fromisoformat(str(record["expired_at"]).replace("Z", "+00:00"))
            if expiry.tzinfo is None or now >= expiry:
                return False
        except (TypeError, ValueError):
            return False
    try:
        refs = json.loads(record["evidence_refs_json"])
        detail = json.loads(record["detail_json"])
        scope = json.loads(claim["scope_json"])
    except (TypeError, ValueError):
        return False
    if (not isinstance(refs, list) or not refs or not all(isinstance(ref, str) for ref in refs)
            or not isinstance(detail, dict) or detail.get("policy_version") != POLICY_VERSION
            or not isinstance(scope, dict)):
        return False
    try:
        if int(detail["claim_version"]) != int(claim["version"]) - 1:
            return False
    except (KeyError, TypeError, ValueError):
        return False
    return bool(assess_evidence(db, {"id": claim_id, "bank_id": bank, "scope": scope}, refs).get("ok"))


def read_claim_state(db: Any, bank: str, claim_id: str) -> dict[str, Any]:
    """A stored in is not current while a newer source revision or a dead grant is unapplied."""
    _refuse_production(db)
    conn = db.connect()
    belief = conn.execute(
        "SELECT status FROM tms_beliefs WHERE node_id=? AND (home_bank_id IS NULL OR home_bank_id=?)",
        (claim_id, bank),
    ).fetchone()
    stored = None if belief is None else str(belief["status"])
    pending = False
    human = False
    if _bank_lifecycle(conn, bank) == "suspended":
        pending = True
    deps = conn.execute(
        "SELECT * FROM cross_bank_dependency WHERE consumer_bank_id=? AND consumer_instance_id=?",
        (bank, claim_id),
    ).fetchall()
    for dep in deps:
        head = conn.execute(
            """
            SELECT revision, lifecycle FROM source_head
            WHERE source_bank_id=? AND source_object_ref=?
            """,
            (dep["source_bank_id"], dep["source_object_ref"]),
        ).fetchone()
        last = dep["last_evaluated_revision"]
        if head is not None and (last is None or int(last) < int(head["revision"])):
            pending = True
        if stored == "in" and not _access_ok(conn, dep):
            pending = True
        if stored == "in" and str(dep["dependency_status"]) in {"SOURCE_REVOKED", "SOURCE_EXPIRED", "ACCESS_UNAVAILABLE", "STALE", "REVALIDATION_REQUIRED"}:
            pending = True
        if _bank_lifecycle(conn, str(dep["source_bank_id"])) == "suspended":
            pending = True
        inbox = conn.execute(
            """
            SELECT result FROM federation_inbox
            JOIN events ON events.event_id = federation_inbox.event_id
            WHERE federation_inbox.consumer_bank_id=?
              AND json_extract(events.payload_json, '$.source_object_ref')=?
            ORDER BY federation_inbox.processed_at DESC, federation_inbox.event_id DESC
            LIMIT 1
            """,
            (bank, dep["source_object_ref"]),
        ).fetchone()
        if inbox is not None and str(inbox["result"]) in {"PROCESSING", "RETRY_REQUIRED", "FAILED"}:
            pending = True
        if inbox is not None and str(inbox["result"]) == "BLOCKED":
            human = True
    if human:
        return {"stored_belief": stored, "current_belief": None, "propagation_status": "human_required", "verified": False, "proof_current": False}
    if pending:
        return {"stored_belief": stored, "current_belief": None, "propagation_status": "PENDING_REVALIDATION", "verified": False, "proof_current": False}
    proof_current = stored == "in"
    return {"stored_belief": stored, "current_belief": stored, "propagation_status": "synced",
            "verified": proof_current and _governed_claim_verified(db, conn, bank, claim_id),
            "proof_current": proof_current}
