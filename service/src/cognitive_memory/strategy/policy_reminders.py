"""Durable time-triggered reminder receipts; no action dispatch."""
from dataclasses import asdict
from datetime import datetime
import json

from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.cognition.reminder_sandbox import IntentEvent, IntentReceipt, ReminderIntent, ReminderSandbox
from cognitive_memory.strategy.policy_compiler import canonical, digest
from cognitive_memory.strategy.task_queue import stamp

TASK_KIND = "wp07.reminder"


def schedule(conn, ir, effect, *, artifact_id, grant, at):
    if not at <= effect.due_at < effect.expires_at:
        raise ValueError("reminder_not_future")
    ref = "wprem_" + digest((artifact_id, effect.target_id))
    scope = ir.scope()
    payload = {"scope": asdict(scope), "grant_id": grant.id, "grant_revision": grant.revision,
               "due_at": effect.due_at.isoformat(), "expires_at": effect.expires_at.isoformat(),
               "artifact_id": artifact_id, "effect_id": effect.effect_id, "history": []}
    clock = stamp(at.timestamp())
    conn.execute(
        """INSERT INTO tasks(id,task_type,status,payload_json,created_at,updated_at,next_attempt_at)
           VALUES(?,?,'wp07_pending',?,?,?,?)""",
        (ref, TASK_KIND, canonical(payload), clock, clock, stamp(effect.due_at.timestamp())),
    )
    return ref


def check_reminder(db, ref, *, bank, cancel, at, authorized):
    with db.transaction() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=? AND task_type=?", (ref, TASK_KIND)).fetchone()
        if row is None:
            raise ValueError("reminder_unavailable")
        payload = json.loads(row["payload_json"])
        spec = payload["scope"]
        scope = ProfileScope(spec["subject"], spec["bank"], tuple(tuple(pair) for pair in spec["context"]))
        if scope.bank != bank or not authorized(conn, scope, payload):
            raise PermissionError("reminder_scope_denied")
        due = datetime.fromisoformat(payload["due_at"])
        until = datetime.fromisoformat(payload["expires_at"])
        intent = ReminderIntent(scope, ref, scope.subject, "clock", payload["grant_id"], frozenset(), due, until)
        history = tuple(IntentReceipt(**{**receipt, "at": datetime.fromisoformat(receipt["at"])})
                        for receipt in payload["history"])
        sandbox = ReminderSandbox(intent, history=history)
        event = IntentEvent(scope, ref + ":due", "clock", due, at) if at >= due and not cancel else None
        receipt = sandbox.transition(now=at, expected_revision=len(history), scope=scope, event=event, cancel=cancel,
                                     authorized=lambda _: authorized(conn, scope, payload), event_visible=lambda _: True,
                                     dependencies_ready=lambda _: True, recheck=lambda: True)
        if receipt is None:
            raise ValueError("reminder_clock_unavailable")
        item = {**asdict(receipt), "at": receipt.at.isoformat()}
        if receipt.revision > len(history):
            payload["history"].append(item)
            conn.execute("UPDATE tasks SET status=?, payload_json=?, updated_at=? WHERE id=?",
                         ("wp07_" + receipt.status, canonical(payload), stamp(at.timestamp()), ref))
        return {**item, "action_executed": False, "delivery": "reminder_only"}
