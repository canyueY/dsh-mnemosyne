"""CLI for the Mnemosyne knowledge library."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import db  # noqa: E402


def _print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2))


def _safe_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def cmd_build(_args: argparse.Namespace) -> int:
    subprocess.run([sys.executable, str(HERE / "build.py")], cwd=PROJECT, check=True)
    return 0


def _open() -> "db.sqlite3.Connection":
    if not db.DB_PATH.is_file():
        raise SystemExit(f"library database missing: {db.DB_PATH}; run build first")
    return db.connect()


def cmd_search(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        rows = db.search(conn, args.query, kind=args.kind, category=args.category, limit=args.limit)
        if args.json:
            _print_json({"query": args.query, "results": rows})
            return 0
        if not rows:
            print("no results")
            return 0
        for row in rows:
            print(f"[{row['kind']}] {row['title']}\n  {row['path']}\n  {row.get('summary') or row.get('snippet') or ''}\n")
        return 0
    finally:
        conn.close()


def cmd_show(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        doc = db.get_document(conn, args.path)
        if doc is None:
            print(f"not found: {args.path}", file=sys.stderr)
            return 1
        if args.meta:
            _print_json({k: doc[k] for k in ("path", "title", "kind", "category", "source", "summary")})
            return 0
        print(doc["body"])
        return 0
    finally:
        conn.close()


def cmd_analyze(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        result = db.analyze(conn, args.path)
        if args.json or not result.get("ok"):
            _print_json(result)
            return 0 if result.get("ok") else 1
        d = result["document"]
        print(f"# {d['title']}\n{d['path']}\n")
        print(f"kind={d['kind']} category={d['category']} source={d['source']}")
        print(f"\n## 依赖 ({len(result['dependencies'])})")
        for edge in result["dependencies"]:
            print(f"- {edge['dst']} ({edge['kind']})")
        print(f"\n## 被依赖 ({len(result['dependents'])})")
        for edge in result["dependents"]:
            print(f"- {edge['src']} ({edge['kind']})")
        print(f"\n## 测试 ({len(result['tests'])})")
        for test in result["tests"]:
            print(f"- {test}")
        print(f"\n## 契约")
        print(f"routes={len(result['routes'])} tables={len(result['tables'])} config_keys={len(result['config_keys'])}")
        print("\n## 分析清单")
        for item in result["analysis_checklist"]:
            print(f"- {item}")
        return 0
    finally:
        conn.close()


def cmd_chain(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        result = db.find_path(conn, args.source, args.target, max_depth=args.depth)
        if args.json or not result.get("ok"):
            _print_json(result)
            return 0 if result.get("ok") else 1
        print(f"# chain {result['from']} → {result['to']}")
        for node in result["nodes"]:
            print(f"- {node}")
        for edge in result["edges"]:
            print(f"  edge {edge['src']} --{edge['kind']}--> {edge['dst']} ({edge['direction']})")
        return 0
    finally:
        conn.close()


def cmd_graph(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        result = db.graph(conn, args.path, depth=args.depth)
        if args.json:
            _print_json(result)
            return 0
        print(f"# graph root={result['root']}")
        for node in result["nodes"]:
            print(f"node {node['path']} [{node['kind']}] {node['title']}")
        for edge in result["edges"]:
            print(f"edge {edge['src']} --{edge['kind']}--> {edge['dst']}")
        return 0
    finally:
        conn.close()


def cmd_books(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        rows = db.books(conn)
        if args.json:
            _print_json(rows)
        else:
            for row in rows:
                print(f"{row['path']}  {row['title']}\n  {row['summary']}\n")
        return 0
    finally:
        conn.close()


def cmd_stats(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        data = {
            "stats": db.stats(conn),
            "generated_at": db.get_meta(conn, "generated_at"),
            "generator": db.get_meta(conn, "generator"),
        }
        _print_json(data)
        return 0
    finally:
        conn.close()


def cmd_symbols(args: argparse.Namespace) -> int:
    conn = _open()
    try:
        rows = conn.execute(
            "SELECT name,kind,signature,line,doc_path FROM symbols WHERE name LIKE ? ORDER BY name LIMIT ?",
            (f"%{args.query}%", max(1, args.limit)),
        ).fetchall()
        if args.json:
            _print_json([dict(r) for r in rows])
        else:
            for row in rows:
                print(f"{row['name']} [{row['kind']}] {row['doc_path']}:{row['line']}\n  {row['signature']}")
        return 0
    finally:
        conn.close()


def cmd_serve(args: argparse.Namespace) -> int:
    from server import serve

    serve(args.host, args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    _safe_stdout()
    parser = argparse.ArgumentParser(description="Mnemosyne knowledge library CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("build", help="scan source and rebuild Markdown + SQLite")
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("search", help="full-text search")
    p.add_argument("query")
    p.add_argument("--kind", default="")
    p.add_argument("--category", default="")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("show", help="print one document")
    p.add_argument("path")
    p.add_argument("--meta", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("analyze", help="analyze one document's chain")
    p.add_argument("path")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("graph", help="walk dependency graph")
    p.add_argument("path")
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_graph)

    p = sub.add_parser("chain", help="find a path between two components")
    p.add_argument("source")
    p.add_argument("target")
    p.add_argument("--depth", type=int, default=6)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_chain)

    p = sub.add_parser("books", help="list curated books")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_books)

    p = sub.add_parser("stats", help="index statistics")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("symbols", help="search symbols")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_symbols)

    p = sub.add_parser("serve", help="serve the local library UI/API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=28700)
    p.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
