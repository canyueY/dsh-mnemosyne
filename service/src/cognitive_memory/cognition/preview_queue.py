"""Durable preview-only tasks, isolated from the general dispatcher."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

from cognitive_memory.cognition.learning_preview import POLICY_VERSION
from cognitive_memory.strategy.fencing import WorkerLeaseManager, assert_lease_writable_conn

_KIND = "u3.preview"
_CONTROL = "u3.preview.control"
_MAX_ATTEMPTS = 3
_MAX_PENDING = 128


def _utc():
    return datetime.now(timezone.utc)


def _task_id(*parts):
    return "u3_" + sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class PreviewLease:
    task_id: str
    generation: int
    token: str
    expires: str


class PreviewQueue:
    def __init__(self, db, *, clock=_utc):
        self.db = db
        self.clock = clock
        self.leases = WorkerLeaseManager(db)

    def enqueue(self, bank, *, cursor="", limit=16):
        if not 1 <= limit <= 32 or len(cursor) > 120:
            raise ValueError("invalid_preview_request")
        now = self.clock().isoformat()
        with self.db.transaction() as conn:
            if not conn.execute("SELECT 1 FROM memory_banks WHERE id=?", (bank,)).fetchone():
                raise ValueError("unknown_bank")
            revisions = conn.execute(
                """WITH selected AS (
                       SELECT id,version FROM claims WHERE bank_id=? AND id>?
                         AND lifecycle NOT IN ('withdrawn','superseded','rejected','retracted','expired')
                         ORDER BY id LIMIT ?
                   )
                   SELECT s.id,s.version,count(ce.id),max(ce.created_at),max(e.updated_at)
                   FROM selected s LEFT JOIN claim_evidence ce ON ce.claim_id=s.id
                   LEFT JOIN evidences e ON e.id=ce.evidence_ref AND e.bank_id=?
                   GROUP BY s.id,s.version ORDER BY s.id""", (bank, cursor, limit, bank),
            ).fetchall()
            task_id = _task_id(bank, cursor, limit, POLICY_VERSION, [tuple(item) for item in revisions])
            row = conn.execute("SELECT status FROM tasks WHERE id=? AND task_type=?", (task_id, _KIND)).fetchone()
            if row:
                return {"task_id": task_id, "deduplicated": True, "state": row["status"]}
            count = conn.execute(
                "SELECT count(*) FROM tasks WHERE task_type=? AND status IN ('u3_queued','u3_leased')", (_KIND,),
            ).fetchone()[0]
            if count >= _MAX_PENDING:
                raise ValueError("preview_queue_full")
            payload = json.dumps({"bank": bank, "cursor": cursor, "limit": limit, "policy_version": POLICY_VERSION})
            conn.execute(
                """INSERT INTO tasks(id,task_type,status,payload_json,created_at,updated_at)
                   VALUES(?,?,'u3_queued',?,?,?)""", (task_id, _KIND, payload, now, now),
            )
        return {"task_id": task_id, "deduplicated": False, "state": "u3_queued"}

    def panel(self):
        with self.db.exclusive() as conn:
            counts = dict(conn.execute("SELECT status,count(*) FROM tasks WHERE task_type=? GROUP BY status", (_KIND,)).fetchall())
            control = self._control(conn)
        return {"states": counts, "pending_limit": _MAX_PENDING, "control": control, "policy_version": POLICY_VERSION}

    def _control(self, conn):
        row = conn.execute("SELECT payload_json FROM tasks WHERE task_type=? AND id=?", (_CONTROL, _CONTROL)).fetchone()
        return json.loads(row[0]) if row else {"stopped": False, "recover_after": None, "reason": "ready"}

    def _set_control(self, conn, payload):
        now = self.clock().isoformat()
        conn.execute(
            """INSERT INTO tasks(id,task_type,status,payload_json,created_at,updated_at)
               VALUES(?,?,'u3_control',?,?,?) ON CONFLICT(id) DO UPDATE
               SET payload_json=excluded.payload_json, updated_at=excluded.updated_at""",
            (_CONTROL, _CONTROL, json.dumps(payload), now, now),
        )
        return payload

    def set_stopped(self, stopped):
        with self.db.transaction() as conn:
            control = self._set_control(conn, {"stopped": stopped, "recover_after": None,
                                               "reason": "manual_stop" if stopped else "manual_resume"})
            if stopped:
                conn.execute(
                    """UPDATE tasks SET status=CASE WHEN attempts>=? THEN 'u3_failed' ELSE 'u3_queued' END,
                       next_attempt_at=NULL,last_error='manual_stop',updated_at=?
                       WHERE task_type=? AND status='u3_leased'""", (_MAX_ATTEMPTS, self.clock().isoformat(), _KIND),
                )
                conn.execute("UPDATE worker_leases SET status='revoked' WHERE resource LIKE 'u3_preview:%'")
            return control

    def _reconcile(self, conn, now):
        return conn.execute(
            """UPDATE tasks SET status=CASE WHEN attempts>=? THEN 'u3_failed' ELSE 'u3_queued' END,
               next_attempt_at=NULL,last_error='lease_expired',updated_at=?
               WHERE task_type=? AND status='u3_leased' AND next_attempt_at<=?""", (_MAX_ATTEMPTS, now, _KIND, now),
        ).rowcount

    def take(self, *, ttl=5):
        if not 0 < ttl <= 15:
            raise ValueError("invalid_preview_lease")
        now = self.clock()
        stamp = now.isoformat()
        with self.db.transaction() as conn:
            recovered = self._reconcile(conn, stamp)
            control = self._control(conn)
            if control["stopped"] or control["recover_after"] and stamp < control["recover_after"]:
                return None, None, control["reason"], recovered
            if control["recover_after"]:
                self._set_control(conn, {"stopped": False, "recover_after": None, "reason": "circuit_recovered"})
            if conn.execute("SELECT 1 FROM tasks WHERE task_type=? AND status='u3_leased' LIMIT 1", (_KIND,)).fetchone():
                return None, None, "worker_busy", recovered
            row = conn.execute(
                """SELECT id,payload_json FROM tasks WHERE task_type=? AND status='u3_queued'
                   ORDER BY updated_at, created_at, id LIMIT 1""", (_KIND,),
            ).fetchone()
            if row is None:
                return None, None, "queue_empty", recovered
            expires = (now + timedelta(seconds=ttl)).isoformat()
            fence = self.leases.acquire(resource="u3_preview:" + row["id"])
            conn.execute(
                """UPDATE tasks SET status='u3_leased',attempts=attempts+1,updated_at=?,next_attempt_at=?
                   WHERE id=?""", (stamp, expires, row["id"]),
            )
            reason = "circuit_recovered" if control["recover_after"] else "leased"
            return PreviewLease(row["id"], fence["generation"], fence["fencing_token"], expires), json.loads(row["payload_json"]), reason, recovered

    def finish(self, lease, *, counts=None):
        """Commit only numerical receipt metadata after a fresh lease and stop check."""
        with self.db.transaction() as conn:
            now = self.clock()
            if self._control(conn)["stopped"] or now.isoformat() >= lease.expires:
                return "interrupted"
            resource = "u3_preview:" + lease.task_id
            row = conn.execute(
                "SELECT attempts, status,next_attempt_at FROM tasks WHERE id=? AND task_type=?", (lease.task_id, _KIND),
            ).fetchone()
            if not row or row["status"] != "u3_leased" or row["next_attempt_at"] != lease.expires:
                return "interrupted"
            assert_lease_writable_conn(conn, fencing_token=lease.token, expected_generation=lease.generation, resource=resource)
            if counts is None:
                state = "u3_failed" if row["attempts"] >= _MAX_ATTEMPTS else "u3_queued"
                self._set_control(conn, {"stopped": False, "reason": "circuit_open",
                                         "recover_after": (now + timedelta(seconds=10)).isoformat()})
            else:
                if set(counts) != {"evaluated", "covered", "counter_total"} or any(type(n) is not int or n < 0 for n in counts.values()):
                    raise ValueError("invalid_preview_receipt")
                self.leases.commit_artifact(fencing_token=lease.token, expected_generation=lease.generation,
                                            resource=resource, artifact=counts)
                state = "u3_completed"
            conn.execute(
                "UPDATE tasks SET status=?,last_error=?,next_attempt_at=NULL,updated_at=? WHERE id=?",
                (state, "preview_failed" if counts is None else "", now.isoformat(), lease.task_id),
            )
            conn.execute("UPDATE worker_leases SET status='released' WHERE resource=?", (resource,))
            return "completed" if counts is not None else "circuit_open"


    def interrupt(self, lease):
        """Publish no result and return an interrupted item to the end of the queue."""
        with self.db.transaction() as conn:
            row = conn.execute(
                """SELECT 1 FROM tasks WHERE id=? AND task_type=? AND status='u3_leased' AND next_attempt_at=?""",
                (lease.task_id, _KIND, lease.expires),
            ).fetchone()
            if row:
                resource = "u3_preview:" + lease.task_id
                assert_lease_writable_conn(conn, fencing_token=lease.token, expected_generation=lease.generation,
                                           resource=resource)
                conn.execute("""UPDATE tasks SET status='u3_queued', attempts=max(0,attempts-1), next_attempt_at=NULL,
                                 last_error='interrupted', updated_at=? WHERE id=?""",
                             (self.clock().isoformat(), lease.task_id))
                conn.execute("UPDATE worker_leases SET status='released' WHERE resource=?", (resource,))
        return "interrupted"
