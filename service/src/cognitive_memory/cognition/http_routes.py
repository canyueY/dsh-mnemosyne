"""HTTP entry points for perception, prediction, and demonstration.

These routes do not call a vision or network provider. Media without a provider
returns 503. Automatic perception stays off.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse

from cognitive_memory.cognition.cache import CognitionCache
from cognitive_memory.cognition.ccp_http import register_ccp_routes
from cognitive_memory.cognition.n1_http import register_n1_routes
from cognitive_memory.cognition.n2_http import register_n2_routes
from cognitive_memory.cognition.policy import load_cognition_policy
from cognitive_memory.core.service import MemoryService
from cognitive_memory.demonstration.social import choose_exemplar, prepare_reproduction
from cognitive_memory.governance.access import AccessContext, make_access_dep
from cognitive_memory.perception.run import correct, perceive
from cognitive_memory.prediction.loop import enqueue_outcome, register_prediction, score_error


def _idempotency_key(access: AccessContext, operation: str, client_key: Any) -> str | None:
    """Bank is stored separately. The key still names actor, operation, and client key."""
    text = str(client_key or "")
    if not text:
        return None
    return f"{access.actor_id}|{operation}|{text}"


def register_cognition_http_routes(app: FastAPI, service: MemoryService, pref: str) -> None:
    from cognitive_memory.perception.sensenow import register_sensenow_routes
    register_ccp_routes(app, service, pref)
    register_n1_routes(app, service, pref)
    register_n2_routes(app, service, pref)
    register_sensenow_routes(app, service, pref)
    write = make_access_dep(permission="memory.write", resource="cognition.http")
    read = make_access_dep(permission="memory.read", resource="cognition.http")
    cache = CognitionCache()
    app.state.cognition_cache = cache

    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _load(table: str, row_id: str) -> dict[str, Any] | None:
        with service.db.transaction() as conn:
            row = conn.execute(f"SELECT body_json FROM {table} WHERE id=?", (row_id,)).fetchone()
        if not row:
            return None
        return json.loads(row["body_json"])

    @app.post(f"{pref}/cognition/predictions")
    def create_prediction(
        body: dict[str, Any] = Body(default_factory=dict),
        access: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        try:
            prediction = register_prediction(body)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_prediction", "message": str(exc)}) from exc
        prediction["bank_id"] = access.banks[0] if access.banks else "personal"
        with service.db.transaction() as conn:
            conn.execute(
                "INSERT INTO cognition_predictions(id, bank_id, body_json, created_at) VALUES (?,?,?,?)",
                (prediction["prediction_id"], prediction["bank_id"], json.dumps(prediction), _now()),
            )
        return {"ok": True, "prediction_id": prediction["prediction_id"], "sealed": True}

    @app.post(f"{pref}/cognition/predictions/{{prediction_id}}/outcomes")
    def prediction_outcome(
        prediction_id: str,
        body: dict[str, Any] = Body(default_factory=dict),
        _: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        if body.get("passed") or body.get("correct"):
            raise HTTPException(status_code=400, detail={"code": "caller_cannot_declare_pass"})
        stored = _load("cognition_predictions", prediction_id)
        if not stored:
            raise HTTPException(status_code=404, detail={"code": "not_found"})
        scored = score_error(stored, body)
        if not scored["ok"]:
            raise HTTPException(status_code=422, detail={"code": scored["detail"]})
        policy = load_cognition_policy()
        queued = enqueue_outcome(stored, scored, threshold=float(policy["schedule"]["severe_error_at"]))
        nxt = queued.get("next_prediction")
        if nxt:
            with service.db.transaction() as conn:
                conn.execute(
                    "INSERT INTO cognition_predictions(id, bank_id, body_json, created_at) VALUES (?,?,?,?)",
                    (nxt["prediction_id"], stored.get("bank_id") or "personal", json.dumps(nxt), _now()),
                )
        return {
            "ok": True,
            "prediction_id": prediction_id,
            "error": scored,
            "prediction_unchanged": True,
            "queued": queued["queued"],
            "next_prediction_id": None if not nxt else nxt["prediction_id"],
            "compared_with_next": queued["compared"],
        }

    @app.post(f"{pref}/cognition/perceptions")
    def create_perception(
        body: dict[str, Any] = Body(default_factory=dict),
        access: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        if body.get("media_refs"):
            raise HTTPException(status_code=503, detail={"code": "provider_unavailable", "retryable": False, "request_id": None})
        policy = load_cognition_policy()
        key = _idempotency_key(access, "perception.create", body.get("idempotency_key"))
        bank_id = access.banks[0] if access.banks else "personal"
        if key:
            with service.db.transaction() as conn:
                prior = conn.execute(
                    "SELECT id FROM cognition_runs WHERE bank_id=? AND idempotency_key=?",
                    (bank_id, key),
                ).fetchone()
            if prior:
                return {"ok": True, "idempotent": True, "run_id": prior["id"], "payload_ignored": True, "automatic_perception": False}
        run = perceive(body)
        run["bank_id"] = bank_id
        run["revision"] = 1
        deferred = bool(body.get("defer")) or len(str(body.get("text") or "")) > int(policy["schedule"]["immediate_char_budget"])
        run["deferred"] = deferred
        with service.db.transaction() as conn:
            conn.execute(
                "INSERT INTO cognition_runs(id, bank_id, parent_id, revision, idempotency_key, body_json, created_at) VALUES (?,?,?,?,?,?,?)",
                (run["run_id"], bank_id, None, 1, key, json.dumps(run), _now()),
            )
        cache_key = cache.key(
            scene_id=body.get("scene_id"),
            scene_version=body.get("scene_version"),
            policy_version=policy["policy_version"],
            model=body.get("model"),
            bank_id=bank_id,
            scope=access.kind,
            permission_revision=access.grant_id or "node",
            dependency_version=str(run["revision"]),
        )
        cache.put(cache_key, run["run_id"], permission_revision=access.grant_id or "node")
        payload = {"ok": True, "run_id": run["run_id"], "status": run["status"], "automatic_perception": False, "deferred": deferred}
        if deferred:
            return JSONResponse(status_code=202, content=payload)
        return payload

    @app.get(f"{pref}/cognition/perceptions/{{run_id}}")
    def get_perception(run_id: str, access: AccessContext = Depends(read)) -> dict[str, Any]:
        stored = _load("cognition_runs", run_id)
        if not stored or "stages" not in stored or (not access.is_node_admin and stored.get("bank_id") not in (access.banks or [])):
            raise HTTPException(status_code=404, detail={"code": "not_found"})
        return {"ok": True, "run": stored}

    @app.post(f"{pref}/cognition/perceptions/{{run_id}}/patches")
    def patch_perception(
        run_id: str,
        body: dict[str, Any] = Body(default_factory=dict),
        access: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        key = _idempotency_key(access, "perception.patch", body.get("idempotency_key")) or ""
        bank_id = access.banks[0] if access.banks else "personal"
        with service.db.transaction() as conn:
            if key:
                prior = conn.execute(
                    "SELECT id, body_json FROM cognition_runs WHERE bank_id=? AND idempotency_key=?",
                    (bank_id, key),
                ).fetchone()
                if prior:
                    return {"ok": True, "idempotent": True, "run_id": prior["id"]}
            current = conn.execute("SELECT revision, body_json FROM cognition_runs WHERE id=?", (run_id,)).fetchone()
        if not current:
            raise HTTPException(status_code=404, detail={"code": "not_found"})
        if int(body.get("expected_revision") or 0) != int(current["revision"]):
            raise HTTPException(status_code=409, detail={"code": "version_conflict"})
        parent = json.loads(current["body_json"])
        if "stages" not in parent or (not access.is_node_admin and parent.get("bank_id") not in (access.banks or [])):
            raise HTTPException(status_code=404, detail={"code": "not_found"})
        child = correct(parent, body)["run"]
        child_id = str(uuid4())
        child["run_id"] = child_id
        child["bank_id"] = bank_id
        child["revision"] = int(current["revision"]) + 1
        with service.db.transaction() as conn:
            conn.execute(
                "INSERT INTO cognition_runs(id, bank_id, parent_id, revision, idempotency_key, body_json, created_at) VALUES (?,?,?,?,?,?,?)",
                (child_id, bank_id, run_id, child["revision"], key or None, json.dumps(child), _now()),
            )
        return {"ok": True, "run_id": child_id, "parent_id": run_id, "status": "superseded"}

    @app.get(f"{pref}/cognition/scenes")
    def list_scenes(_: AccessContext = Depends(read)) -> dict[str, Any]:
        policy = load_cognition_policy()
        return {
            "ok": True,
            "policy_version": policy["policy_version"],
            "infer_from_query": False,
            "executable": False,
            "scenes": list(policy["scene"]["known"]),
        }

    @app.post(f"{pref}/cognition/demonstrations")
    def create_demonstration(
        body: dict[str, Any] = Body(default_factory=dict),
        _: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        chosen = choose_exemplar(body)
        if not chosen["ok"]:
            raise HTTPException(status_code=422, detail={"code": chosen["detail"]})
        return chosen

    @app.post(f"{pref}/cognition/demonstrations/{{demonstration_id}}/reproduce")
    def reproduce_demonstration(
        demonstration_id: str,
        body: dict[str, Any] = Body(default_factory=dict),
        _: AccessContext = Depends(write),
    ) -> dict[str, Any]:
        # This resolver is installed by the host, never from request JSON.
        result = prepare_reproduction(body, receipt_resolver=getattr(app.state, "demonstration_receipt_resolver", None))
        result["demonstration_id"] = demonstration_id
        if result.get("detail") == "real_tool_receipt_required":
            raise HTTPException(status_code=503, detail={"code": "provider_unavailable", "executed": False})
        if not result["ok"]:
            raise HTTPException(status_code=403, detail={"code": result["detail"], "executed": False})
        return result

    from cognitive_memory.cognition.n3_http import register_n3_routes

    register_n3_routes(app, service, pref)
