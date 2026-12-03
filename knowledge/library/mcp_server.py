"""Minimal stdio MCP server for the Mnemosyne knowledge library.

No third-party dependencies. Use as an MCP server command:

    .venv/Scripts/python.exe knowledge/library/mcp_server.py

Tools: mne_search, mne_get_doc, mne_analyze, mne_graph, mne_books, mne_stats.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db  # noqa: E402

PROTOCOL = "2024-11-05"

TOOLS = [
    {
        "name": "mne_search",
        "description": "Search Mnemosyne docs/components by keyword; returns paths and summaries.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "keyword, e.g. 检索, evidence, DSH"},
                "kind": {"type": "string", "description": "optional: service/test/book/existing-doc"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "mne_get_doc",
        "description": "Read one Markdown page by catalog path (or a unique suffix).",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "mne_analyze",
        "description": "Analyze one component: dependencies, dependents, tests, routes, tables, checklist.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "mne_graph",
        "description": "Walk the component dependency/test graph around a document.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "depth": {"type": "integer", "minimum": 1, "maximum": 4},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
    },
    {
        "name": "mne_chain",
        "description": "Find the shortest component chain between two catalog documents.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "from": {"type": "string"},
                "to": {"type": "string"},
                "depth": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["from", "to"],
            "additionalProperties": False,
        },
    },
    {
        "name": "mne_books",
        "description": "List curated MNE topic books and reading order.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "mne_stats",
        "description": "Knowledge index statistics.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=2)


def _call(name: str, args: dict[str, Any]) -> str:
    conn = db.connect()
    try:
        if name == "mne_search":
            rows = db.search(
                conn,
                str(args.get("query") or ""),
                kind=str(args.get("kind") or ""),
                limit=int(args.get("limit") or 20),
            )
            return _text({"query": args.get("query"), "results": rows})
        if name == "mne_get_doc":
            doc = db.get_document(conn, str(args.get("path") or ""))
            if doc is None:
                return _text({"ok": False, "error": "document not found"})
            return doc["body"]
        if name == "mne_analyze":
            return _text(db.analyze(conn, str(args.get("path") or "")))
        if name == "mne_graph":
            return _text(db.graph(conn, str(args.get("path") or ""), depth=int(args.get("depth") or 1)))
        if name == "mne_chain":
            return _text(db.find_path(
                conn,
                str(args.get("from") or ""),
                str(args.get("to") or ""),
                max_depth=int(args.get("depth") or 6),
            ))
        if name == "mne_books":
            return _text({"books": db.books(conn)})
        if name == "mne_stats":
            return _text({"stats": db.stats(conn), "generated_at": db.get_meta(conn, "generated_at")})
        raise ValueError(f"unknown tool: {name}")
    finally:
        conn.close()


def handle(request: dict[str, Any]) -> dict[str, Any] | None:
    method = request.get("method")
    req_id = request.get("id")
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mne-library", "version": "1.0.0"},
            },
        }
    if method in {"notifications/initialized", "initialized"}:
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params") or {}
        name = str(params.get("name") or "")
        args = params.get("arguments") or {}
        try:
            text = _call(name, args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}], "isError": False},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}"}], "isError": True},
            }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"method not found: {method}"},
    }


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
            response = handle(request)
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            sys.stderr.write(f"mne-library mcp error: {exc}\n")
            sys.stderr.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
