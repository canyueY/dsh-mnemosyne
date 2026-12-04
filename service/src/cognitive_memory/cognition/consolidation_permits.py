"""One-use Permit binding for the consolidation boundary."""
from datetime import datetime
from typing import Literal
from cognitive_memory.cognition import consolidation_round as rounds
from cognitive_memory.core.service import MemoryService
from cognitive_memory.governance.write_permits import (
    GrantCredentials, PermitCredentials, PermitError, lookup, _authorize, _consume,
    _encode, _issue_row, _load, _now, _receipt, _sha,
)

Operation = Literal["apply", "rollback"]

def _intent(service, operation, round_id, preview):
    if not isinstance(round_id, str) or not rounds._ROUND_ID.fullmatch(round_id):
        raise PermitError("invalid_round")
    if operation == "apply":
        if not isinstance(preview, dict):
            raise PermitError("preview_required")
        rounds._check_plan(service, preview, round_id)
        if not (preview["planned_promotions"] or preview.get("planned_discards")):
            raise PermitError("empty_round")
        if rounds._load_round(service, round_id) is not None:
            raise PermitError("round_already_started")
        return preview["bank"], preview["digest"]
    if operation != "rollback":
        raise PermitError("unsupported_operation")
    current = rounds._load_round(service, round_id)
    if not current or current.get("execution_status") != "applied":
        raise PermitError("rollback_plan_unavailable")
    if not any(item.get("status") in {"promoted", "discarded"} for item in current["results"].values()):
        raise PermitError("empty_rollback")
    return current["bank"], _sha(_encode(current))


def issue(service: MemoryService, *, access: GrantCredentials, operation: Operation,
          round_id: str, preview: dict | None = None, ttl_seconds: int = 300) -> dict:
    """Issue from the local operator command. The raw permit is returned once."""
    service.db.ensure_schema()
    with service.db.transaction() as conn:
        bank, intent = _intent(service, operation, round_id, preview)
        return _issue_row(conn, access=access, bank=bank, operation=operation, target=round_id,
                          intent=intent, ttl_seconds=ttl_seconds, at=_now())


def execute(service: MemoryService, *, access: GrantCredentials, permit: PermitCredentials,
            operation: Operation, round_id: str, preview: dict | None = None) -> dict:
    """The one use, durable receipt, versions, and all batch effects share one SQLite transaction."""
    service.db.ensure_schema()
    # Lock order is the same as the existing maintenance commands.
    with rounds._round_lock(service), service.db.transaction() as conn:
        row = _load(conn, access, permit)
        if row["round_id"] != round_id or row["operation"] != operation:
            raise PermitError("permit_intent_mismatch")
        if operation == "apply":
            if not isinstance(preview, dict):
                raise PermitError("preview_required")
            rounds._check_plan(service, preview, round_id)
            if preview["digest"] != row["intent_sha256"]:
                raise PermitError("permit_intent_mismatch")
        prior = _receipt(row)
        if prior:
            return {"status": "committed", "replayed": True, **prior}
        expiry = datetime.fromisoformat(row["expires_at"])
        if _now() >= expiry:
            raise PermitError("permit_expired")
        bank, intent = _intent(service, operation, round_id, preview)
        if (bank, intent) != (row["bank_id"], row["intent_sha256"]):
            raise PermitError("permit_intent_mismatch")

        if operation == "apply":
            outcome = rounds._apply_batch(service, preview, confirm=round_id, lock_held=True)
            expected = len(preview["planned_promotions"]) + len(preview.get("planned_discards", ()))
            effects = [{"memory_id": ref, "version": result["applied_version"], "effect": result["status"]}
                       for ref, result in sorted(outcome["results"].items())
                       if result["status"] in {"promoted", "discarded"}]
            if outcome["execution_status"] != "applied" or len(effects) != expected:
                raise PermitError("batch_preconditions_changed")
        else:
            outcome = rounds._rollback_batch(service, round_id, confirm=round_id, lock_held=True)
            effects = [{**item, "effect": "restored"} for item in outcome["rollback"]["restored"]]
        now = _now()
        if now >= expiry:
            raise PermitError("permit_expired")
        _authorize(conn, access, bank, row["grant_revision"])
        return _consume(conn, row, effects=effects, now=now)
