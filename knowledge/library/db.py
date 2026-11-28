"""SQLite catalog for the Mnemosyne knowledge library.

Pure standard library. The database is a rebuildable index over Markdown files;
Markdown remains the source of truth.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_ROOT = PROJECT_ROOT / "knowledge"
DB_PATH = KNOWLEDGE_ROOT / "library.db"

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  kind TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '',
  module TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  facts TEXT NOT NULL DEFAULT '{}',
  line_count INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS symbols (
  id INTEGER PRIMARY KEY,
  doc_path TEXT NOT NULL,
  name TEXT NOT NULL,
  kind TEXT NOT NULL,
  signature TEXT NOT NULL DEFAULT '',
  line INTEGER NOT NULL DEFAULT 0,
  doc TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS edges (
  src TEXT NOT NULL,
  dst TEXT NOT NULL,
  kind TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (src, dst, kind)
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_documents_kind ON documents(kind);
CREATE INDEX IF NOT EXISTS idx_documents_category ON documents(category);
CREATE INDEX IF NOT EXISTS idx_symbols_name ON symbols(name);
CREATE INDEX IF NOT EXISTS idx_edges_src ON edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst);
CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
  path, title, body, tokenize='unicode61'
);
"""


def connect(path: str | Path = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def reset(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DELETE FROM symbols;
        DELETE FROM edges;
        DELETE FROM documents;
        DELETE FROM documents_fts;
        DELETE FROM meta;
        """
    )
    conn.commit()


def insert_document(conn: sqlite3.Connection, doc: dict[str, Any]) -> None:
    facts = doc.get("facts") or {}
    conn.execute(
        """
        INSERT INTO documents
          (path,title,kind,category,module,summary,source,body,facts,line_count,updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            doc["path"],
            doc.get("title") or doc["path"],
            doc.get("kind") or "component",
            doc.get("category") or "",
            doc.get("module") or "",
            doc.get("summary") or "",
            doc.get("source") or "",
            doc.get("body") or "",
            json.dumps(facts, ensure_ascii=False),
            int(doc.get("line_count") or 0),
            doc.get("updated_at") or "",
        ),
    )


def insert_symbol(conn: sqlite3.Connection, doc_path: str, symbol: dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO symbols (doc_path,name,kind,signature,line,doc) VALUES (?,?,?,?,?,?)",
        (
            doc_path,
            symbol.get("name") or "",
            symbol.get("kind") or "symbol",
            symbol.get("signature") or "",
            int(symbol.get("line") or 0),
            symbol.get("doc") or "",
        ),
    )


def insert_edge(
    conn: sqlite3.Connection, src: str, dst: str, kind: str, note: str = ""
) -> None:
    if not src or not dst or src == dst:
        return
    conn.execute(
        "INSERT OR IGNORE INTO edges (src,dst,kind,note) VALUES (?,?,?,?)",
        (src, dst, kind, note),
    )


def rebuild_fts(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM documents_fts")
    conn.execute(
        "INSERT INTO documents_fts (path,title,body) SELECT path,title,body FROM documents"
    )


def set_meta(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO meta (key,value) VALUES (?,?)",
        (key, json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value),
    )


def get_meta(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    if row is None:
        return default
    value = row["value"]
    try:
        return json.loads(value)
    except Exception:
        return value


def search(
    conn: sqlite3.Connection,
    query: str,
    *,
    kind: str = "",
    category: str = "",
    limit: int = 20,
) -> list[dict[str, Any]]:
    q = (query or "").strip()
    if not q:
        return []
    limit = max(1, min(100, int(limit or 20)))
    clauses = []
    params: list[Any] = [q]
    if kind:
        clauses.append("d.kind = ?")
        params.append(kind)
    if category:
        clauses.append("d.category LIKE ?")
        params.append(f"{category}%")
    where = (" AND " + " AND ".join(clauses)) if clauses else ""
    sql = f"""
      SELECT d.path,d.title,d.kind,d.category,d.summary,
             snippet(documents_fts, 2, '[', ']', '…', 18) AS snippet,
             bm25(documents_fts) AS rank
      FROM documents_fts
      JOIN documents d ON d.path = documents_fts.path
      WHERE documents_fts MATCH ?{where}
      ORDER BY rank
      LIMIT ?
    """
    try:
        rows = conn.execute(sql, [*params, limit]).fetchall()
    except sqlite3.OperationalError:
        rows = []
    if not rows:
        like = f"%{q}%"
        sql2 = """
          SELECT path,title,kind,category,summary,
                 substr(body,1,220) AS snippet, 0 AS rank
          FROM documents
          WHERE (title LIKE ? OR body LIKE ? OR summary LIKE ?)
        """
        p2: list[Any] = [like, like, like]
        if kind:
            sql2 += " AND kind = ?"
            p2.append(kind)
        if category:
            sql2 += " AND category LIKE ?"
            p2.append(f"{category}%")
        sql2 += " LIMIT ?"
        p2.append(limit)
        rows = conn.execute(sql2, p2).fetchall()
    return [dict(row) for row in rows]


def list_documents(
    conn: sqlite3.Connection,
    *,
    kind: str = "",
    category: str = "",
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    sql = "SELECT path,title,kind,category,module,summary,line_count FROM documents"
    params: list[Any] = []
    clauses = []
    if kind:
        clauses.append("kind=?")
        params.append(kind)
    if category:
        clauses.append("category LIKE ?")
        params.append(f"{category}%")
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY category, title LIMIT ? OFFSET ?"
    params.extend([max(1, min(200, int(limit))), max(0, int(offset))])
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def get_document(conn: sqlite3.Connection, ident: str) -> dict[str, Any] | None:
    ident = (ident or "").strip().replace("\\", "/")
    row = conn.execute(
        "SELECT * FROM documents WHERE path=? OR source=?", (ident, ident)
    ).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT * FROM documents WHERE path LIKE ? ORDER BY length(path) LIMIT 1",
            (f"%{ident}",),
        ).fetchone()
    if row is None:
        return None
    doc = dict(row)
    doc["facts"] = json.loads(doc["facts"] or "{}")
    doc["symbols"] = [
        dict(r)
        for r in conn.execute(
            "SELECT name,kind,signature,line,doc FROM symbols WHERE doc_path=? ORDER BY line",
            (doc["path"],),
        ).fetchall()
    ]
    doc["edges"] = [
        dict(r)
        for r in conn.execute(
            "SELECT src,dst,kind,note FROM edges WHERE src=? OR dst=? ORDER BY kind,src,dst",
            (doc["path"], doc["path"]),
        ).fetchall()
    ]
    return doc


def graph(conn: sqlite3.Connection, path: str, *, depth: int = 1) -> dict[str, Any]:
    start = (path or "").replace("\\", "/")
    depth = max(1, min(4, int(depth)))
    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    seen_edges = set()
    frontier = {start}
    for _ in range(depth):
        next_frontier: set[str] = set()
        for node in frontier:
            row = conn.execute(
                "SELECT path,title,kind,category FROM documents WHERE path=?", (node,)
            ).fetchone()
            if row:
                nodes[node] = dict(row)
            for edge in conn.execute(
                "SELECT src,dst,kind,note FROM edges WHERE src=? OR dst=?", (node, node)
            ).fetchall():
                key = (edge["src"], edge["dst"], edge["kind"])
                if key not in seen_edges:
                    seen_edges.add(key)
                    edges.append(dict(edge))
                other = edge["dst"] if edge["src"] == node else edge["src"]
                if other and other not in nodes:
                    next_frontier.add(other)
        frontier = next_frontier
        if not frontier:
            break
    return {"root": start, "nodes": list(nodes.values()), "edges": edges}


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    docs = conn.execute("SELECT COUNT(*) AS n FROM documents").fetchone()["n"]
    symbols = conn.execute("SELECT COUNT(*) AS n FROM symbols").fetchone()["n"]
    edges = conn.execute("SELECT COUNT(*) AS n FROM edges").fetchone()["n"]
    by_kind = [
        dict(r)
        for r in conn.execute(
            "SELECT kind, COUNT(*) AS n FROM documents GROUP BY kind ORDER BY n DESC"
        ).fetchall()
    ]
    by_category = [
        dict(r)
        for r in conn.execute(
            "SELECT category, COUNT(*) AS n FROM documents GROUP BY category ORDER BY n DESC LIMIT 40"
        ).fetchall()
    ]
    return {
        "documents": docs,
        "symbols": symbols,
        "edges": edges,
        "by_kind": by_kind,
        "by_category": by_category,
    }


def find_path(conn: sqlite3.Connection, src: str, dst: str, *, max_depth: int = 6) -> dict[str, Any]:
    """Shortest component path, traversing imports/tests in either direction."""
    src = (src or "").replace("\\", "/")
    dst = (dst or "").replace("\\", "/")
    if get_document(conn, src) is None or get_document(conn, dst) is None:
        return {"ok": False, "error": "source or destination document not found"}
    max_depth = max(1, min(10, int(max_depth)))
    queue: list[tuple[str, list[str], list[dict[str, Any]]]] = [(src, [src], [])]
    seen = {src}
    while queue:
        node, path, edges = queue.pop(0)
        if node == dst:
            return {"ok": True, "from": src, "to": dst, "nodes": path, "edges": edges}
        if len(path) > max_depth:
            continue
        rows = conn.execute(
            "SELECT src,dst,kind FROM edges WHERE src=? OR dst=?", (node, node)
        ).fetchall()
        for row in rows:
            other = row["dst"] if row["src"] == node else row["src"]
            if other in seen:
                continue
            seen.add(other)
            step = {"src": row["src"], "dst": row["dst"], "kind": row["kind"], "direction": "out" if row["src"] == node else "in"}
            queue.append((other, path + [other], edges + [step]))
    return {"ok": False, "error": f"no path within {max_depth} steps", "from": src, "to": dst}


def analyze(conn: sqlite3.Connection, path: str) -> dict[str, Any]:
    doc = get_document(conn, path)
    if doc is None:
        return {"ok": False, "error": f"document not found: {path}"}
    facts = doc.get("facts") or {}
    outgoing = [
        e for e in doc["edges"] if e["src"] == doc["path"] and e["kind"] != "tested_by"
    ]
    incoming = [e for e in doc["edges"] if e["dst"] == doc["path"]]
    tests = [e["dst"] for e in doc["edges"] if e["src"] == doc["path"] and e["kind"] == "tested_by"]
    checklist = [
        f"先阅读本组件职责与入口：{doc['title']}",
        "确认上游调用方和下游依赖，避免只看单文件。",
        "核对 API/工具契约、数据库表与配置键是否同时变化。",
        "检查失败路径、幂等与权限边界，而不只检查 happy path。",
        "用 catalog 中的测试映射找到至少一个回归测试；没有则先补。",
    ]
    if doc["kind"] == "test":
        checklist = [
            "确认测试覆盖的是产品契约而不是仅辅助函数。",
            "检查 fixture 是否使用临时 Bank，避免触碰真实记忆。",
            "确认失败时能复现具体断言，而不是吞异常。",
        ]
    return {
        "ok": True,
        "document": {
            "path": doc["path"],
            "title": doc["title"],
            "kind": doc["kind"],
            "category": doc["category"],
            "source": doc["source"],
            "summary": doc["summary"],
        },
        "symbols": doc["symbols"],
        "routes": facts.get("routes", []),
        "tables": facts.get("tables", []),
        "config_keys": facts.get("config_keys", []),
        "dependencies": outgoing,
        "dependents": incoming,
        "tests": tests,
        "analysis_checklist": checklist,
    }


def books(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in conn.execute(
            "SELECT path,title,kind,category,summary FROM documents WHERE kind='book' ORDER BY path"
        ).fetchall()
    ]


def close(conn: sqlite3.Connection) -> None:
    conn.close()
