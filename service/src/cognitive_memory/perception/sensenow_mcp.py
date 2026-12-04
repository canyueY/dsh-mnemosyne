"""Scoped, opt-in Sense Now MCP JSON over loopback Streamable HTTP."""
import json
import os

from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from urllib.parse import urlsplit

from cognitive_memory.governance.ingestion import IngestionGovernanceError
from cognitive_memory.governance.policy import PolicyDeniedError
from cognitive_memory.identity.grants import AgentAccessError
from cognitive_memory.perception.sensenow_artifacts import fail
from cognitive_memory.perception.sensenow_store import authorize, capture_episode, read_episode

_PROTOCOLS = ("2025-03-26", "2025-06-18")
_HOSTS = {"localhost", "127.0.0.1", "::1"}
_MAX_INPUT_BYTES = 12 * 1024 * 1024
_SCOPE = {"bank_id": {"type": "string"}, "scope": {"type": "string"}}
TOOLS = [
    {
        "name": "sensenow_capture",
        "description": "Save one user-confirmed episode as unverified source material.",
        "inputSchema": {"type": "object", "properties": {**_SCOPE, "userConfirmed": {"const": True},
            "protocol": {"const": "sensenow.capture.v1"}, "video_key": {"type": "string"},
            "index_version": {"type": "string"}, "idempotency_key": {"type": "string"},
            "episode": {"type": "object"}, "evidence": {"type": "array", "minItems": 1, "maxItems": 24}},
            "required": [*_SCOPE, "userConfirmed", "protocol", "video_key", "index_version", "idempotency_key", "episode", "evidence"]},
    },
    {
        "name": "sensenow_read",
        "description": "Read an explicitly selected episode or one source-bound media anchor.",
        "inputSchema": {"type": "object", "properties": {**_SCOPE, "run_id": {"type": "string"},
            "item_id": {"type": "string"}, "anchor_index": {"type": "integer", "minimum": 0}},
            "required": [*_SCOPE, "run_id"], "additionalProperties": False},
        "annotations": {"readOnlyHint": True},
    },
]


def _local_headers(request):
    if not request.client or request.client.host not in _HOSTS:
        fail("loopback_required", 403)
    try:
        parsed = urlsplit("//" + request.headers.get("host", ""))
        if parsed.hostname not in _HOSTS or parsed.username or parsed.path or parsed.query or parsed.fragment:
            fail("loopback_host_required", 403)
        origin = request.headers.get("origin")
        if origin is not None:
            allowed = urlsplit(origin)
            if allowed.scheme not in {"http", "https"} or origin.split("://", 1)[-1] != parsed.netloc:
                fail("origin_denied", 403)
    except ValueError:
        fail("invalid_host", 403)
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        fail("agent_bearer_required", 401)
    return (
        (request.headers.get("x-agent-id", ""), token, request.headers.get("x-task-context-id", "")),
        request.headers.get("x-bank-id", ""), request.headers.get("x-sense-scope", ""),
    )


def _dispatch(service, req, caller, bank, scope, version):
    method, params = req["method"], req.get("params", {})
    if method != "tools/call":
        with service.db.transaction():
            authorize(service.db, caller, bank, scope, "memory.read")
        if method == "initialize":
            requested = params.get("protocolVersion", version)
            return {"protocolVersion": requested if requested in _PROTOCOLS else _PROTOCOLS[-1],
                    "serverInfo": {"name": "sensenow", "version": "2.0.0"}, "capabilities": {"tools": {}}}
        if method in {"ping", "notifications/initialized"}:
            return {}
        if method == "tools/list":
            return {"tools": TOOLS}
        raise LookupError(method)
    args = params.get("arguments")
    if not isinstance(args, dict):
        fail("invalid_tool_arguments")
    if (args.get("bank_id"), args.get("scope")) != (bank, scope):
        fail("request_scope_mismatch", 403)
    name = params.get("name")
    if name == "sensenow_capture":
        data = capture_episode(service, caller, args)
    elif name == "sensenow_read" and set(args) <= {*_SCOPE, "run_id", "item_id", "anchor_index"}:
        if not isinstance(args.get("run_id"), str) or ("item_id" in args and not isinstance(args["item_id"], str)):
            fail("explicit_episode_required")
        data = read_episode(service, caller, **args)
    else:
        raise LookupError(name)
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}


def register_sensenow_mcp(app, service):
    if os.environ.get("MNEMOSYNE_SENSENOW_MCP") != "1" or service.db.startup_read_only:
        return

    @app.get("/mcp/sensenow")
    def no_stream(request: Request):
        caller, bank, scope = _local_headers(request)
        with service.db.transaction():
            try:
                authorize(service.db, caller, bank, scope, "memory.read")
            except AgentAccessError as exc:
                fail(exc.code, 403)
        return Response(status_code=405, headers={"Allow": "POST"})

    @app.post("/mcp/sensenow")
    async def rpc(request: Request):
        caller, bank, scope = _local_headers(request)
        version = request.headers.get("mcp-protocol-version", _PROTOCOLS[0])
        if version not in _PROTOCOLS:
            fail("unsupported_mcp_version", 400)
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            fail("json_required", 415)
        data = bytearray()
        async for part in request.stream():
            if len(data) + len(part) > _MAX_INPUT_BYTES:
                fail("capture_byte_budget", 413)
            data.extend(part)
        try:
            req = json.loads(data)
        except (UnicodeDecodeError, ValueError, RecursionError):
            fail("invalid_json", 400)
        if (not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str)
            or not isinstance(req.get("params", {}), dict)
            or ("id" in req and type(req["id"]) not in {int, str})
            or ("id" not in req and req["method"] != "notifications/initialized")):
            fail("invalid_rpc_request", 400)
        try:
            result = await run_in_threadpool(_dispatch, service, req, caller, bank, scope, version)
        except AgentAccessError as exc:
            fail(exc.code, 403)
        except (IngestionGovernanceError, PolicyDeniedError):
            fail("capture_ingestion_review_required", 403)
        except LookupError:
            return JSONResponse({"jsonrpc": "2.0", "id": req.get("id"),
                                 "error": {"code": -32601, "message": "Unsupported MCP method or tool"}})
        except HTTPException as exc:
            if exc.status_code in {403, 409, 413}:
                raise
            result = {"isError": True, "content": [{"type": "text", "text": str(exc.detail["code"])}]}
        if "id" not in req:
            return Response(status_code=202)
        return {"jsonrpc": "2.0", "id": req["id"], "result": result}
