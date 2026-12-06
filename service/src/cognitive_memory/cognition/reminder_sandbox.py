"""Isolated intent trigger state machine. Receipts are reminder data for a sandbox consumer."""
from dataclasses import dataclass
from datetime import datetime
from threading import RLock
from typing import Callable, Literal

from cognitive_memory.cognition.profile_scope import ProfileScope, absolute_time


@dataclass(frozen=True)
class ReminderIntent:
    scope: ProfileScope
    ref: str
    owner: str
    trigger: str
    authorization_ref: str
    dependencies: frozenset[str]
    valid_from: datetime
    valid_to: datetime

    def __post_init__(self):
        if (self.owner != self.scope.subject or not all(x.strip() for x in (
                self.ref, self.trigger, self.authorization_ref)) or
                absolute_time(self.valid_from) >= absolute_time(self.valid_to)):
            raise ValueError("invalid authorized intent")


@dataclass(frozen=True)
class IntentEvent:
    scope: ProfileScope
    ref: str
    trigger: str
    occurred_at: datetime
    recorded_at: datetime


@dataclass(frozen=True)
class IntentReceipt:
    intent_ref: str
    event_ref: str | None
    revision: int
    status: Literal["pending", "reminder_ready", "cancelled", "expired"]
    at: datetime


class ReminderSandbox:
    """Serialize test events per intent. No persistent store or delivery side effects."""

    def __init__(self, intent: ReminderIntent, *, history: tuple[IntentReceipt, ...] = ()):
        self.intent = intent
        self._lock = RLock()
        if any(item.intent_ref != intent.ref or item.revision != i or absolute_time(item.at) != item.at
               for i, item in enumerate(history, 1)) or len(history) > 2:
            raise ValueError("invalid_persisted_reminder_history")
        self._history = list(history)

    def transition(self, *, now: datetime, expected_revision: int, scope: ProfileScope,
                   event: IntentEvent | None, cancel: bool, authorized: Callable[[str], bool],
                   event_visible: Callable[[str], bool],
                   dependencies_ready: Callable[[frozenset[str]], bool],
                   recheck: Callable[[], bool]) -> IntentReceipt | None:
        intent = self.intent
        if scope != intent.scope or not recheck() or not authorized(intent.authorization_ref):
            return None
        if cancel and event is not None:
            raise ValueError("cancel and trigger are separate transitions")
        at = absolute_time(now)
        with self._lock:
            last = self._history[-1] if self._history else None
            revision = last.revision if last else 0
            current = last.status if last else "pending"
            if last and at < last.at:
                return None
            status = current
            receipt_event = None
            if current not in ("expired", "cancelled"):
                if cancel:
                    status = "cancelled"
                elif at >= absolute_time(intent.valid_to):
                    status = "expired"
                elif current == "pending" and event is not None:
                    occurred, recorded = absolute_time(event.occurred_at), absolute_time(event.recorded_at)
                    if (event.scope == scope and event.ref.strip() and event.trigger == intent.trigger
                            and absolute_time(intent.valid_from) <= occurred <= recorded <= at
                            and event_visible(event.ref) and dependencies_ready(intent.dependencies)):
                        status, receipt_event = "reminder_ready", event.ref
            outgoing_ref = receipt_event if status != current else last.event_ref if last else None
            if (outgoing_ref is not None and not event_visible(outgoing_ref)
                    or not authorized(intent.authorization_ref) or not recheck()):
                return None
            if status == current:
                return last or IntentReceipt(intent.ref, None, 0, "pending", at)
            if revision != expected_revision:
                return None
            result = IntentReceipt(intent.ref, receipt_event, revision + 1, status, at)
            self._history.append(result)
            return result

    def receipt_history(self, *, scope: ProfileScope, authorized: Callable[[str], bool],
                        event_visible: Callable[[str], bool],
                        recheck: Callable[[], bool]) -> tuple[IntentReceipt, ...] | None:
        if scope != self.intent.scope or not recheck():
            return None
        with self._lock:
            if (not authorized(self.intent.authorization_ref)
                    or not all(r.event_ref is None or event_visible(r.event_ref) for r in self._history)
                    or not recheck()):
                return None
            return tuple(self._history)
