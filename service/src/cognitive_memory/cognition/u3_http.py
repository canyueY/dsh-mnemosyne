"""Explicit U3 previews and manually dispatched, isolated maintenance."""
from time import monotonic
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints

from cognitive_memory.cognition.learning_preview import preview_correction, preview_learning, preview_prediction_error, preview_schema
from cognitive_memory.cognition.lifecycle_preview import preview_lifecycle
from cognitive_memory.cognition.maintenance_sandbox import run_isolated_probe
from cognitive_memory.cognition.preview_queue import PreviewQueue
from cognitive_memory.governance.access import make_access_dep
from cognitive_memory.strategy.fencing import FencingError

TextID = Annotated[str, StringConstraints(min_length=1, max_length=120)]
Bank = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Correction(Input):
    bank_id: Bank
    claim_id: TextID
    explicit: StrictBool


class Prediction(Input):
    bank_id: Bank
    prediction_id: TextID
    observation_id: TextID


class Sample(Input):
    value: float
    context: TextID | None = None


class Schema(Input):
    bank_id: Bank
    claim_id: TextID
    target: TextID | None = None
    entity_compatible: bool | None = None
    time_compatible: bool | None = None
    novel: bool | None = None
    applicability_changed: bool = False
    loss_notes: list[TextID] = Field(default_factory=list, max_length=8)
    samples: list[Sample] = Field(default_factory=list, max_length=64)


class LifecycleItem(Input):
    memory_id: TextID
    action: Literal["promote", "archive", "suppress", "restore"]
    axis: Literal["retention", "expression"] | None = None
    from_version: int | None = Field(default=None, ge=1)


class Lifecycle(Input):
    bank_id: Bank
    items: list[LifecycleItem] = Field(min_length=1, max_length=32)


class Enqueue(Input):
    bank_id: Bank
    cursor: str = Field("", max_length=120)
    limit: int = Field(16, ge=1, le=32)


class Stop(Input):
    stopped: StrictBool


class Costs(Input):
    request_id: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
    tokens: int | None = Field(default=None, ge=0)
    human_reviews: int | None = Field(default=None, ge=0)
    rework_ms: float | None = Field(default=None, ge=0)
    benefit: float | None = Field(default=None, ge=0)
    cost: float | None = Field(default=None, ge=0)
    safety_passed: bool | None = None


def register_u3_routes(app, service, pref, telemetry):
    read = make_access_dep(permission="memory.read", resource="cognition.u3.preview")
    control = make_access_dep(permission="memory.write", resource="cognition.u3.operations")
    queue = PreviewQueue(service.db) if telemetry is not None else None
    base = f"{pref}/cognition/u3"

    def admin(access):
        if not access.is_node_admin:
            raise HTTPException(403, detail="node_admin_required")

    def operation(access):
        admin(access)
        if queue is None or service.db.startup_read_only:
            raise HTTPException(409, detail="u3_operations_disabled")

    def checked(fn, *args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except ValueError as exc:
            reason = str(exc)
            if not reason.isascii() or not reason.replace("_", "").isalnum():
                reason = "invalid_u3_input"
            raise HTTPException(422, detail=reason) from exc

    @app.get(f"{base}/learning")
    def learning(bank_id: Bank, after: str = Query("", max_length=120), limit: int = Query(16, ge=1, le=32),
                 access=Depends(read)):
        admin(access)
        return checked(preview_learning, service.db, bank_id, after=after, limit=limit)

    @app.post(f"{base}/correction/preview")
    def correction(body: Correction, access=Depends(read)):
        admin(access)
        return checked(preview_correction, service.db, body.bank_id, body.claim_id, explicit=body.explicit)

    @app.post(f"{base}/prediction/preview")
    def prediction(body: Prediction, access=Depends(read)):
        admin(access)
        return checked(preview_prediction_error, service.db, body.bank_id, body.prediction_id, body.observation_id)

    @app.post(f"{base}/schema/preview")
    def schema(body: Schema, access=Depends(read)):
        admin(access)
        args = body.model_dump(exclude={"bank_id", "claim_id"})
        return checked(preview_schema, service.db, body.bank_id, body.claim_id, **args)

    @app.post(f"{base}/lifecycle/preview")
    def lifecycle(body: Lifecycle, access=Depends(read)):
        admin(access)
        return checked(preview_lifecycle, service, body.bank_id, [item.model_dump() for item in body.items])

    @app.get(f"{base}/operations")
    def status(access=Depends(control)):
        operation(access)
        panel = queue.panel()
        return {**panel, "quota": telemetry.quota(panel["states"].get("u3_queued", 0))}

    @app.post(f"{base}/operations/enqueue")
    def enqueue(body: Enqueue, access=Depends(control)):
        operation(access)
        return checked(queue.enqueue, body.bank_id, cursor=body.cursor, limit=body.limit)

    @app.post(f"{base}/operations/stop")
    def stop(body: Stop, access=Depends(control)):
        operation(access)
        return queue.set_stopped(body.stopped)

    @app.post(f"{base}/operations/costs")
    def costs(body: Costs, access=Depends(control)):
        operation(access)
        return checked(telemetry.ledger.record_runtime_costs, **body.model_dump())

    @app.post(f"{base}/operations/run")
    def run(request: Request, access=Depends(control)):
        operation(access)
        panel = queue.panel()
        if panel["control"]["stopped"]:
            return {"state": "manual_stop"}
        fence = telemetry.fence()
        quota = telemetry.quota(panel["states"].get("u3_queued", 0) + panel["states"].get("u3_leased", 0))
        if quota["status"] != "ready" or min(quota["resources"].values()) < 1 or fence[1] or telemetry.fence() != fence:
            return {"state": quota["status"] if quota["status"] != "ready" else "no_budget", "quota": quota}
        lease, payload, reason, recovered = queue.take(ttl=5)
        if lease is None:
            return {"state": reason, "reconciled": recovered}
        started = monotonic()

        def interrupted():
            return telemetry.fence() != fence or queue.panel()["control"]["stopped"]

        detail = None
        try:
            counts = run_isolated_probe(service.db.path, payload, interrupted=interrupted, deadline=started + 4)
            if counts is None or interrupted():
                state = queue.interrupt(lease)
            else:
                state = queue.finish(lease, counts=counts)
        except (OSError, ValueError):
            state = queue.finish(lease) if not interrupted() else queue.interrupt(lease)
        except FencingError:
            state = "interrupted"
        else:
            if state == "completed":
                detail = counts
        telemetry.measure(request.state.u3_stamp[0], run_id=telemetry.safe_run_id(lease.task_id), stage="maintenance",
                          elapsed=(monotonic() - started) * 1000, evaluated=1, successful=int(state == "completed"))
        return {"state": state, "receipt": detail, "reconciled": recovered, "admission": reason,
                "lease_generation": lease.generation, "quota": quota}
