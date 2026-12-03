"""Local Mnemosyne knowledge-library HTTP service.

Standard library only. Run:
    python knowledge/library/server.py --port 28700
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db  # noqa: E402

UI_PATH = HERE / "ui.html"


def json_response(handler: BaseHTTPRequestHandler, data: object, status: int = 200) -> None:
    raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("content-type", "application/json; charset=utf-8")
    handler.send_header("content-length", str(len(raw)))
    handler.send_header("cache-control", "no-store")
    handler.send_header("access-control-allow-origin", "*")
    handler.end_headers()
    handler.wfile.write(raw)


def text_response(handler: BaseHTTPRequestHandler, text: str, status: int = 200, ctype: str = "text/plain; charset=utf-8") -> None:
    raw = text.encode("utf-8")
    handler.send_response(status)
    handler.send_header("content-type", ctype)
    handler.send_header("content-length", str(len(raw)))
    handler.send_header("cache-control", "no-store")
    handler.end_headers()
    handler.wfile.write(raw)


class Handler(BaseHTTPRequestHandler):
    server_version = "MneLibrary/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        if os.environ.get("MNE_LIBRARY_QUIET") == "1":
            return
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("access-control-allow-origin", "*")
        self.send_header("access-control-allow-methods", "GET, POST, OPTIONS")
        self.send_header("access-control-allow-headers", "content-type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        q = parse_qs(parsed.query)
        try:
            if parsed.path in {"/", "/index.html"}:
                if UI_PATH.is_file():
                    text_response(self, UI_PATH.read_text(encoding="utf-8"), ctype="text/html; charset=utf-8")
                else:
                    text_response(self, "ui.html not found", 404)
                return
            if parsed.path == "/api/health":
                json_response(self, {"ok": True, "service": "mne-library", "db": str(db.DB_PATH)})
                return
            if parsed.path == "/api/stats":
                conn = db.connect()
                try:
                    json_response(self, {"ok": True, "stats": db.stats(conn), "meta": {
                        "generated_at": db.get_meta(conn, "generated_at"),
                        "generator": db.get_meta(conn, "generator"),
                    }})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/search":
                conn = db.connect()
                try:
                    rows = db.search(
                        conn,
                        q.get("q", [""])[0],
                        kind=q.get("kind", [""])[0],
                        category=q.get("category", [""])[0],
                        limit=int(q.get("limit", ["20"])[0] or 20),
                    )
                    json_response(self, {"ok": True, "query": q.get("q", [""])[0], "results": rows})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/docs":
                conn = db.connect()
                try:
                    rows = db.list_documents(
                        conn,
                        kind=q.get("kind", [""])[0],
                        category=q.get("category", [""])[0],
                        limit=int(q.get("limit", ["50"])[0] or 50),
                        offset=int(q.get("offset", ["0"])[0] or 0),
                    )
                    json_response(self, {"ok": True, "documents": rows})
                finally:
                    conn.close()
                return
            if parsed.path in {"/api/doc", "/api/docs/get"}:
                ident = q.get("path", q.get("id", [""]))[0]
                conn = db.connect()
                try:
                    doc = db.get_document(conn, ident)
                    if doc is None:
                        json_response(self, {"ok": False, "error": f"not found: {ident}"}, 404)
                    else:
                        json_response(self, {"ok": True, "document": doc})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/read":
                ident = q.get("path", [""])[0]
                conn = db.connect()
                try:
                    doc = db.get_document(conn, ident)
                    if doc is None:
                        text_response(self, f"not found: {ident}", 404)
                    else:
                        text_response(self, doc["body"], ctype="text/markdown; charset=utf-8")
                finally:
                    conn.close()
                return
            if parsed.path == "/api/symbols":
                conn = db.connect()
                try:
                    query = q.get("q", [""])[0]
                    rows = conn.execute(
                        "SELECT name,kind,signature,line,doc_path FROM symbols "
                        "WHERE name LIKE ? ORDER BY name LIMIT ?",
                        (f"%{query}%", max(1, min(100, int(q.get("limit", ["30"])[0] or 30)))),
                    ).fetchall()
                    json_response(self, {"ok": True, "symbols": [dict(r) for r in rows]})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/graph":
                conn = db.connect()
                try:
                    path = q.get("path", [""])[0]
                    depth = int(q.get("depth", ["1"])[0] or 1)
                    json_response(self, {"ok": True, "graph": db.graph(conn, path, depth=depth)})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/chain":
                conn = db.connect()
                try:
                    result = db.find_path(
                        conn,
                        q.get("from", [""])[0],
                        q.get("to", [""])[0],
                        max_depth=int(q.get("depth", ["6"])[0] or 6),
                    )
                    json_response(self, result, 200 if result.get("ok") else 404)
                finally:
                    conn.close()
                return
            if parsed.path == "/api/analyze":
                conn = db.connect()
                try:
                    path = q.get("path", [""])[0]
                    result = db.analyze(conn, path)
                    json_response(self, result, 200 if result.get("ok") else 404)
                finally:
                    conn.close()
                return
            if parsed.path == "/api/books":
                conn = db.connect()
                try:
                    json_response(self, {"ok": True, "books": db.books(conn)})
                finally:
                    conn.close()
                return
            if parsed.path == "/api/categories":
                conn = db.connect()
                try:
                    rows = conn.execute(
                        "SELECT category, COUNT(*) AS n FROM documents GROUP BY category ORDER BY n DESC"
                    ).fetchall()
                    json_response(self, {"ok": True, "categories": [dict(r) for r in rows]})
                finally:
                    conn.close()
                return
            text_response(self, "not found", 404)
        except Exception as exc:  # keep API diagnostics local and useful
            json_response(self, {"ok": False, "error": str(exc)}, 500)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/reindex":
            # Deliberately not exposed by default. Use the CLI build command so
            # indexing never writes while another process is reading the DB.
            json_response(self, {"ok": False, "error": "run: python knowledge/library/build.py"}, 400)
            return
        json_response(self, {"ok": False, "error": "not found"}, 404)


def serve(host: str = "127.0.0.1", port: int = 28700) -> None:
    if not db.DB_PATH.is_file():
        raise SystemExit(f"library database missing: {db.DB_PATH}; run build.py first")
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Mnemosyne Library: http://{host}:{port}/")
    print(f"DB: {db.DB_PATH}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=28700)
    args = parser.parse_args()
    serve(args.host, args.port)
