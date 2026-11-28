"""Generate the Mnemosyne Markdown knowledge base and library index.

Run from the project root:
    .venv/Scripts/python.exe knowledge/library/build.py

The generator is intentionally standard-library only. It reads product source,
tests, configuration, and existing reports; writes one Markdown catalog page per
source file plus curated index pages; then rebuilds library.db.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
KNOWLEDGE = PROJECT / "knowledge"
CATALOG = KNOWLEDGE / "catalog"
BOOKS = KNOWLEDGE / "books"
DB_PATH = KNOWLEDGE / "library.db"

sys.path.insert(0, str(HERE))
import db as libdb  # noqa: E402

EXCLUDED_PARTS = {
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "pytest-of-残月Y",
    "tmp",
    "tmp1ezmu0qk",
    "tmp7ihx2iz8",
    "release-dist",
    "knowledge",
}
SOURCE_EXTENSIONS = {".py", ".js", ".mjs", ".yml", ".yaml", ".sql", ".json"}
CONFIG_NAMES = {"package.json", "cordis.patch.yml", "dsh.plugin.json", "pyproject.toml"}
MAX_EXISTING_DOC_BODY = 120_000


def rel(path: Path) -> str:
    return path.relative_to(PROJECT).as_posix()


def sha(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()[:12]


def clean_name(text: str) -> str:
    text = re.sub(r"[^\w\u4e00-\u9fff.-]+", "-", text, flags=re.UNICODE)
    return text.strip("-") or "untitled"


def short(text: str, limit: int = 220) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:limit] + ("…" if len(text) > limit else "")


def iter_files(root: Path) -> list[Path]:
    out = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        if path.name in {"package-lock.json", "pnpm-lock.yaml", "tsconfig.tsbuildinfo"}:
            continue
        if path.suffix.lower() not in SOURCE_EXTENSIONS and path.name not in CONFIG_NAMES:
            continue
        out.append(path)
    return sorted(out, key=lambda p: rel(p).lower())


def source_files() -> list[Path]:
    roots = [
        PROJECT / "service" / "src",
        PROJECT / "service" / "tests",
        PROJECT / "service" / "scripts",
        PROJECT / "src",
        PROJECT / "dsh",
        PROJECT / "legacy",
        PROJECT / "scripts",
    ]
    out: list[Path] = []
    for root in roots:
        if root.is_dir():
            out.extend(iter_files(root))
    for name in sorted(CONFIG_NAMES):
        path = PROJECT / name
        if path.is_file():
            out.append(path)
    return sorted(set(out), key=lambda p: rel(p).lower())


def existing_doc_files() -> list[Path]:
    roots = [PROJECT / "service" / "docs", PROJECT / "engineering", PROJECT]
    out: set[Path] = set()
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.md"):
            if any(part in EXCLUDED_PARTS for part in path.parts):
                continue
            if path.is_relative_to(KNOWLEDGE):
                continue
            out.add(path)
    return sorted(out, key=lambda p: rel(p).lower())


def module_name(path: Path) -> str:
    try:
        r = path.relative_to(PROJECT).as_posix()
    except ValueError:
        return path.stem
    if r.startswith("service/src/"):
        r = r[len("service/src/"):]
    elif r.startswith("src/"):
        r = r[len("src/"):]
    elif r.startswith("service/tests/"):
        r = r[len("service/tests/"):]
    elif r.startswith("service/scripts/"):
        r = r[len("service/scripts/"):]
    r = r.rsplit(".", 1)[0]
    r = r.replace("/", ".")
    if r.endswith(".__init__"):
        r = r[: -len(".__init__")]
    return r


def category_for(path: Path) -> tuple[str, str]:
    r = rel(path)
    if r.startswith("service/src/"):
        rest = r[len("service/src/"):]
        parts = rest.split("/")
        domain = parts[1] if len(parts) > 2 else parts[0]
        return f"service/{domain}", "service"
    if r.startswith("service/tests/"):
        return "tests", "test"
    if r.startswith("service/scripts/"):
        return "service-scripts", "component"
    if r.startswith("src/"):
        return "dsh-adapter", "component"
    if r.startswith("dsh/"):
        return "dsh", "config"
    if r.startswith("legacy/"):
        return "legacy", "component"
    if r.startswith("scripts/"):
        return "scripts", "component"
    return "config", "config"


def doc_path_for(path: Path) -> str:
    cat, _ = category_for(path)
    r = rel(path)
    if r.startswith("service/src/"):
        # Keep the intuitive catalog/service/cognitive_memory/... tree; the
        # finer domain remains available as the document category.
        p = Path(r[len("service/src/"):]).with_suffix(".md")
        return f"catalog/service/{p.as_posix()}"
    if r.startswith("service/tests/"):
        r = r[len("service/tests/"):]
    elif r.startswith("src/"):
        r = r[len("src/"):]
    elif r.startswith("service/scripts/"):
        r = r[len("service/scripts/"):]
    p = Path(r)
    suffix = ".md"
    if p.suffix:
        p = p.with_suffix(suffix)
    else:
        p = p.with_name(p.name + suffix)
    return f"catalog/{cat}/{p.as_posix()}"


def link(from_doc: str, to_doc: str, label: str | None = None) -> str:
    if not to_doc:
        return label or ""
    from_dir = Path(from_doc).parent
    target = os.path.relpath(to_doc, from_dir).replace("\\", "/")
    return f"[{label or Path(to_doc).stem}]({target})"


def parse_python(path: Path, text: str) -> dict[str, Any]:
    info: dict[str, Any] = {
        "summary": "",
        "imports": [],
        "symbols": [],
        "routes": [],
        "tables": [],
        "config_keys": [],
        "parse_error": "",
    }
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        info["parse_error"] = f"SyntaxError: {exc}"
        return info
    info["summary"] = ast.get_docstring(tree) or ""
    cur_module = module_name(path)
    package = cur_module.rsplit(".", 1)[0] if "." in cur_module else ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                info["imports"].append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level and package:
                parts = package.split(".")
                base = ".".join(parts[: max(0, len(parts) - node.level + 1)] + ([base] if base else []))
            if base:
                info["imports"].append(base)
                for alias in node.names:
                    if alias.name != "*":
                        info["imports"].append(f"{base}.{alias.name}")
    if info["imports"]:
        info["imports"] = sorted(set(x for x in info["imports"] if x))

    def decorators(node: ast.AST) -> list[str]:
        out = []
        for d in getattr(node, "decorator_list", []) or []:
            try:
                out.append(ast.unparse(d))
            except Exception:
                out.append(getattr(d, "id", ""))
        return out

    def signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
        try:
            args = ast.unparse(node.args)
        except Exception:
            args = "..."
        ret = ""
        if node.returns is not None:
            try:
                ret = f" -> {ast.unparse(node.returns)}"
            except Exception:
                pass
        prefix = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
        return f"{prefix}def {node.name}({args}){ret}"

    def add_symbol(node: ast.AST, kind: str, prefix: str = "") -> None:
        name = getattr(node, "name", "")
        if not name:
            return
        start = getattr(node, "lineno", 0)
        end = getattr(node, "end_lineno", start)
        doc = ast.get_docstring(node) or ""
        decs = decorators(node)
        if kind == "class":
            sig = f"class {name}"
        else:
            sig = signature(node)  # type: ignore[arg-type]
        info["symbols"].append(
            {
                "name": f"{prefix}{name}",
                "kind": kind,
                "signature": sig,
                "line": start,
                "end_line": end,
                "doc": doc,
                "decorators": decs,
            }
        )
        if kind == "class":
            for child in node.body:  # type: ignore[attr-defined]
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add_symbol(child, "method", f"{name}.")

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add_symbol(node, "function")
        elif isinstance(node, ast.ClassDef):
            add_symbol(node, "class")
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id.isupper():
                    try:
                        value = ast.unparse(node.value)
                    except Exception:
                        value = ""
                    info["symbols"].append(
                        {
                            "name": target.id,
                            "kind": "constant",
                            "signature": f"{target.id} = {value[:160]}",
                            "line": node.lineno,
                            "end_line": getattr(node, "end_lineno", node.lineno),
                            "doc": "",
                            "decorators": [],
                        }
                    )
    # Route decorators + literal/f-string paths.
    for node in ast.walk(tree):
        for dec in getattr(node, "decorator_list", []) or []:
            try:
                src = ast.unparse(dec)
            except Exception:
                continue
            if re.search(r"\.(get|post|put|patch|delete|route)\s*\(", src):
                route = src
                m = re.findall(r"[\"']([^\"']+)[\"']", src)
                if m:
                    route = m[-1]
                info["routes"].append(
                    {
                        "path": route,
                        "handler": getattr(node, "name", ""),
                        "line": getattr(node, "lineno", 0),
                        "decorator": src,
                    }
                )
    info["tables"] = sorted(set(re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"']?(\w+)", text, re.I)))
    info["config_keys"] = sorted(set(re.findall(r"[\"'](auto_start|service_root|data_dir|python|base_url|token|auto_capture|enable|timeout_sec)[\"']\s*:", text)))
    return info


def parse_js(path: Path, text: str) -> dict[str, Any]:
    info: dict[str, Any] = {
        "summary": "",
        "imports": [],
        "symbols": [],
        "routes": [],
        "tables": [],
        "config_keys": [],
        "parse_error": "",
    }
    imports = set()
    for m in re.finditer(r"""import\s+(?:[^'"]+?\s+from\s+)?['"]([^'"]+)['"]""", text):
        imports.add(m.group(1))
    for m in re.finditer(r"""require\s*\(\s*['"]([^'"]+)['"]\s*\)""", text):
        imports.add(m.group(1))
    info["imports"] = sorted(imports)
    for m in re.finditer(r"export\s+(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(([^)]*)\)", text):
        info["symbols"].append(
            {
                "name": m.group(1),
                "kind": "function",
                "signature": f"function {m.group(1)}({short(m.group(2), 120)})",
                "line": text[: m.start()].count("\n") + 1,
                "end_line": 0,
                "doc": "",
                "decorators": [],
            }
        )
    for m in re.finditer(r"export\s+(?:const|let|var)\s+([A-Za-z_$][\w$]*)", text):
        info["symbols"].append(
            {
                "name": m.group(1),
                "kind": "constant",
                "signature": f"const {m.group(1)}",
                "line": text[: m.start()].count("\n") + 1,
                "end_line": 0,
                "doc": "",
                "decorators": [],
            }
        )
    for m in re.finditer(r"(?:app|router)\.(get|post|put|patch|delete)\s*\(\s*['\"]([^'\"]+)", text):
        info["routes"].append(
            {"path": m.group(2), "handler": "", "line": text[: m.start()].count("\n") + 1, "decorator": m.group(0)}
        )
    for m in re.finditer(r"toolSpec\([^,]+,\s*['\"]([^'\"]+)['\"]", text):
        info["routes"].append({"path": f"tool:{m.group(1)}", "handler": m.group(1), "line": 0, "decorator": "toolSpec"})
    info["config_keys"] = sorted(set(re.findall(r"[\"'](auto_start|service_root|data_dir|python|base_url|token|auto_capture|port|host)[\"']\s*[:,]", text)))
    return info


def parse_config(path: Path, text: str) -> dict[str, Any]:
    info: dict[str, Any] = {
        "summary": f"{path.name} configuration",
        "imports": [],
        "symbols": [],
        "routes": [],
        "tables": [],
        "config_keys": [],
        "parse_error": "",
    }
    if path.suffix == ".json":
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                info["config_keys"] = sorted(str(k) for k in data.keys())
        except Exception as exc:
            info["parse_error"] = str(exc)
    elif path.suffix in {".yml", ".yaml"}:
        info["config_keys"] = sorted(
            set(re.findall(r"^([A-Za-z_][\w-]*):", text, re.M))
        )[:40]
    return info


def parse_source(path: Path, text: str) -> dict[str, Any]:
    if path.suffix == ".py":
        return parse_python(path, text)
    if path.suffix in {".js", ".mjs"}:
        return parse_js(path, text)
    return parse_config(path, text)


def build_records() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    files = source_files()
    records: list[dict[str, Any]] = []
    source_to_doc: dict[str, str] = {}
    by_module: dict[str, list[str]] = defaultdict(list)
    symbols_by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        cat, kind = category_for(path)
        info = parse_source(path, text)
        doc_path = doc_path_for(path)
        source_to_doc[rel(path)] = doc_path
        mod = module_name(path) if path.suffix in {".py", ".js", ".mjs"} else ""
        if mod:
            by_module[mod].append(doc_path)
        title = mod or rel(path)
        summary = short(info.get("summary") or "")
        records.append(
            {
                "path": doc_path,
                "title": title,
                "kind": kind,
                "category": cat,
                "module": mod,
                "summary": summary,
                "source": rel(path),
                "body": "",
                "line_count": text.count("\n") + 1,
                "updated_at": "",
                "hash": sha(text),
                "info": info,
                "text": text,
                "deps": [],
                "tests": [],
                "facts": {
                    "routes": info.get("routes", []),
                    "tables": info.get("tables", []),
                    "config_keys": info.get("config_keys", []),
                },
            }
        )
        for sym in info.get("symbols", []):
            symbols_by_doc[doc_path].append(sym)

    # Resolve Python imports and JS relative imports to catalog docs.
    for rec in records:
        src = rec["source"]
        info = rec["info"]
        deps: list[str] = []
        for imp in info.get("imports", []):
            if imp.startswith(".") and rec["module"]:
                base_dir = Path(src).parent
                target = (base_dir / imp).resolve()
                try:
                    target_rel = target.relative_to(PROJECT).as_posix()
                except ValueError:
                    continue
                match = source_to_doc.get(target_rel + ".py") or source_to_doc.get(target_rel + ".js") or source_to_doc.get(target_rel + ".mjs")
                if match:
                    deps.append(match)
                continue
            candidates = [imp]
            if rec["module"]:
                candidates.append(f"{rec['module'].rsplit('.', 1)[0]}.{imp}")
            for cand in candidates:
                match = by_module.get(cand)
                if match:
                    deps.extend(match)
                    break
                prefix = [d for m, docs in by_module.items() if m == cand or m.startswith(cand + ".") for d in docs]
                if prefix:
                    deps.extend(prefix)
                    break
        rec["deps"] = sorted(set(deps))

    # Map tests by module/file references, then reverse source references.
    tests = [r for r in records if r["kind"] == "test"]
    for rec in records:
        if rec["kind"] == "test":
            continue
        needles = [rec["module"], Path(rec["source"]).stem]
        needles = [n for n in needles if n and len(n) > 3]
        hits = []
        for test in tests:
            t = test["text"]
            if any(n in t for n in needles):
                hits.append(test["path"])
        rec["tests"] = hits[:20]

    return records, symbols_by_doc, tests


def symbol_markdown(symbols: list[dict[str, Any]]) -> str:
    if not symbols:
        return "_本文件没有可解析的顶层符号。_\n"
    lines = ["| 符号 | 类型 | 行 | 签名/说明 |", "| --- | --- | ---: | --- |"]
    details: list[str] = []
    for sym in symbols:
        doc = short(sym.get("doc") or "", 160).replace("|", "\\|")
        sig = (sym.get("signature") or "").replace("|", "\\|")
        lines.append(f"| `{sym['name']}` | {sym['kind']} | {sym.get('line', 0)} | `{sig}` {doc} |")
        if sym.get("doc") and len(sym["doc"]) > 160:
            details.append(f"### `{sym['name']}`\n\n{sym['doc'].strip()}\n")
    out = "\n".join(lines) + "\n"
    if details:
        out += "\n" + "\n".join(details)
    return out


def source_link(doc_path: str, source: str) -> str:
    base = KNOWLEDGE / doc_path
    target = os.path.relpath(PROJECT / source, base.parent).replace("\\", "/")
    return f"[`{source}`]({target})"


def render_record(rec: dict[str, Any], all_by_path: dict[str, dict[str, Any]]) -> str:
    src = rec["source"]
    deps = rec["deps"]
    tests = rec["tests"]
    facts = rec["facts"]
    body = [
        f"# {rec['title']}",
        "",
        f"> 自动生成组件文档 · 源文件 {source_link(rec['path'], src)} · {rec['line_count']} 行 · hash `{rec['hash']}`",
        "",
        "## 1. 定位",
        "",
        "| 项 | 值 |",
        "| --- | --- |",
        f"| 组件路径 | `{rec['path']}` |",
        f"| 源码路径 | `{src}` |",
        f"| 模块 | `{rec['module'] or '-'}` |",
        f"| 分类 | `{rec['category']}` |",
        f"| 文档类型 | `{rec['kind']}` |",
        f"| 行数 | {rec['line_count']} |",
        "",
        "## 2. 职责",
        "",
        (rec["info"].get("summary") or rec["summary"] or "_源码没有模块级 docstring；以符号和依赖为准。_").strip(),
        "",
        "## 3. 公开符号",
        "",
        symbol_markdown(rec["_symbols"]),
        "## 4. 导入与依赖",
        "",
    ]
    if rec["info"].get("imports"):
        body.append("原始导入：\n")
        for imp in rec["info"]["imports"][:80]:
            body.append(f"- `{imp}`")
    else:
        body.append("_无显式导入。_")
    body.append("")
    body.append("内部依赖（可在知识库中跳转）：\n")
    if deps:
        for dep in deps:
            target = all_by_path.get(dep)
            body.append(f"- {link(rec['path'], dep, target['title'] if target else dep)}")
    else:
        body.append("_没有解析到内部模块依赖。_")
    body.append("")
    body.append("## 5. 被谁使用")
    body.append("")
    dependents = rec.get("dependents", [])
    if dependents:
        for dep in dependents[:80]:
            target = all_by_path.get(dep)
            body.append(f"- {link(rec['path'], dep, target['title'] if target else dep)}")
    else:
        body.append("_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_")
    body.append("")
    body.append("## 6. 契约事实")
    body.append("")
    if facts.get("routes"):
        body.append("### API / 工具入口\n")
        for route in facts["routes"][:80]:
            body.append(
                f"- `{route.get('path')}` → `{route.get('handler') or '-'}`"
                f"（第 {route.get('line') or '?'} 行）"
            )
        body.append("")
    if facts.get("tables"):
        body.append("### 数据库表\n")
        for table in facts["tables"]:
            body.append(f"- `{table}`")
        body.append("")
    if facts.get("config_keys"):
        body.append("### 配置键\n")
        for key in facts["config_keys"]:
            body.append(f"- `{key}`")
        body.append("")
    if not any(facts.get(k) for k in ("routes", "tables", "config_keys")):
        body.append("_本文件没有解析到路由、数据库表或配置键。_")
    body.append("")
    body.append("## 7. 关联测试")
    body.append("")
    if tests:
        for test in tests:
            target = all_by_path.get(test)
            body.append(f"- {link(rec['path'], test, target['title'] if target else test)}")
    else:
        body.append("_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_")
    body.append("")
    body.append("## 8. 分析检查清单")
    body.append("")
    if rec["kind"] == "test":
        body.extend(
            [
                "- 确认它验证的是产品契约，不是仅验证辅助函数。",
                "- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。",
                "- 失败时保留具体断言与错误栈。",
            ]
        )
    else:
        body.extend(
            [
                "- 先确认调用方、入口和失败路径，再看实现细节。",
                "- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。",
                "- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。",
                "- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。",
            ]
        )
    body.append("")
    body.append("## 9. 源码定位")
    body.append("")
    body.append(f"直接打开 {source_link(rec['path'], src)}。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。")
    body.append("")
    return "\n".join(body)


def make_doc_records() -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    records, symbols_by_doc, _tests = build_records()
    all_by_path = {r["path"]: r for r in records}
    for rec in records:
        rec["_symbols"] = symbols_by_doc.get(rec["path"], [])
    # Reverse dependency map for render.
    reverse: dict[str, list[str]] = defaultdict(list)
    for rec in records:
        for dep in rec["deps"]:
            reverse[dep].append(rec["path"])
    for rec in records:
        rec["dependents"] = sorted(set(reverse.get(rec["path"], [])))
        rec["body"] = render_record(rec, all_by_path)
    return records, symbols_by_doc


def existing_docs() -> list[dict[str, Any]]:
    out = []
    for path in existing_doc_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        title_match = re.search(r"^#\s+(.+)$", text, re.M)
        title = title_match.group(1).strip() if title_match else path.stem
        top = rel(path).split("/")[0]
        category = f"existing/{top}" if top in {"service", "engineering"} else "existing/root"
        out.append(
            {
                "path": "resources/" + rel(path),
                "title": title,
                "kind": "existing-doc",
                "category": category,
                "module": "",
                "summary": short(text, 240),
                "source": rel(path),
                "body": text[:MAX_EXISTING_DOC_BODY],
                "line_count": text.count("\n") + 1,
                "updated_at": "",
                "facts": {},
            }
        )
    return out


def books() -> list[dict[str, Any]]:
    out = []
    for path in sorted(BOOKS.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title_match = re.search(r"^#\s+(.+)$", text, re.M)
        out.append(
            {
                "path": "books/" + path.name,
                "title": title_match.group(1).strip() if title_match else path.stem,
                "kind": "book",
                "category": "books",
                "module": "",
                "summary": short(re.sub(r"^#.*$", "", text, flags=re.M), 240),
                "source": "",
                "body": text,
                "line_count": text.count("\n") + 1,
                "updated_at": "",
                "facts": {},
            }
        )
    return out


def write_catalog(records: list[dict[str, Any]]) -> None:
    CATALOG.mkdir(parents=True, exist_ok=True)
    # Remove only generated catalog files; keep the directory README if present.
    for path in CATALOG.rglob("*.md"):
        path.unlink()
    for rec in records:
        target = KNOWLEDGE / rec["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rec["body"], encoding="utf-8")


def copy_doc_assets() -> None:
    pairs = [
        (PROJECT / "service" / "docs" / "assets", KNOWLEDGE / "resources" / "service" / "docs" / "assets"),
        (PROJECT / "legacy" / "dsh-plugin" / "docs" / "assets", KNOWLEDGE / "resources" / "legacy" / "dsh-plugin" / "docs" / "assets"),
    ]
    for src, dst in pairs:
        if not src.is_dir():
            continue
        dst.mkdir(parents=True, exist_ok=True)
        for path in src.rglob("*"):
            if not path.is_file():
                continue
            target = dst / path.relative_to(src)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.stat().st_size != path.stat().st_size:
                shutil.copy2(path, target)


def write_resources_index(existing: list[dict[str, Any]]) -> None:
    resources_dir = KNOWLEDGE / "resources"
    resources_dir.mkdir(parents=True, exist_ok=True)
    for path in resources_dir.glob("*.md"):
        path.unlink()
    for doc in existing:
        target = KNOWLEDGE / doc["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        header = (
            f"# {doc['title']}\n\n"
            f"> 原文档 {source_link(doc['path'], doc['source'])}。"
            "以下内容由原文档索引而来，正文仍以原文件为准。\n\n"
        )
        target.write_text(header + doc["body"], encoding="utf-8")
    lines = [
        "# 既有文档索引",
        "",
        "> 项目原有的设计、审计、工程报告和运行说明。它们作为资源书进入图书馆全文索引。",
        "",
        "| 标题 | 知识库副本 | 原路径 |",
        "| --- | --- | --- |",
    ]
    for doc in sorted(existing, key=lambda d: d["source"]):
        lines.append(
            f"| {doc['title']} | [{Path(doc['path']).stem}]({doc['path']}) | "
            f"{source_link('resources.md', doc['source'])} |"
        )
    (KNOWLEDGE / "resources.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_symbols_index(records: list[dict[str, Any]], symbols_by_doc: dict[str, list[dict[str, Any]]]) -> None:
    rows = []
    for rec in records:
        for sym in symbols_by_doc.get(rec["path"], []):
            rows.append((sym.get("name", ""), sym.get("kind", ""), rec["path"], sym.get("line", 0), sym.get("signature", "")))
    rows.sort(key=lambda x: (x[0].lower(), x[2]))
    lines = [
        "# 全局符号索引",
        "",
        f"共 {len(rows)} 个可解析符号（函数、类、方法、常量）。这是源码的入口索引；完整上下文请打开对应组件页。",
        "",
        "| 符号 | 类型 | 组件 | 行 | 签名 |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for name, kind, doc, line, sig in rows:
        link_text = f"[{name}]({doc})"
        safe_sig = sig.replace("|", "\\|")[:180]
        lines.append(f"| `{link_text}` | {kind} | `{doc}` | {line} | `{safe_sig}` |")
    (KNOWLEDGE / "SYMBOLS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_index(records: list[dict[str, Any]], existing: list[dict[str, Any]], books_list: list[dict[str, Any]]) -> None:
    counts = Counter(r["category"].split("/")[0] for r in records)
    lines = [
        "# Mnemosyne 知识库总索引",
        "",
        f"生成时间：{datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}",
        "",
        f"- 组件/测试/配置文件文档：**{len(records)}**",
        f"- 既有文档：**{len(existing)}**",
        f"- 主题书：**{len(books_list)}**",
        "",
        "## 主题书",
        "",
    ]
    for doc in books_list:
        lines.append(f"- [{doc['title']}]({doc['path']})")
    lines += ["", "## 组件分类", "", "| 分类 | 文档数 |", "| --- | ---: |"]
    for cat, count in sorted(counts.items()):
        lines.append(f"| `{cat}` | {count} |")
    lines += [
        "",
        "## 快速入口",
        "",
        "- [总览与阅读路径](books/00-总览与阅读路径.md)",
        "- [总体架构](books/01-架构与边界.md)",
        "- [记忆生命周期](books/02-记忆生命周期.md)",
        "- [检索与上下文](books/03-检索与上下文.md)",
        "- [认知更新与证据](books/04-认知更新与证据.md)",
        "- [API / 工具 / MCP](books/05-API与工具.md)",
        "- [存储与数据模型](books/06-存储与数据模型.md)",
        "- [DSH 适配与桌宠链路](books/07-DSH适配与桌宠链路.md)",
        "- [测试、运维与故障分析](books/08-测试运维与故障分析.md)",
        "- [Agent 分析手册](books/09-Agent分析手册.md)",
        "- [工作区与管理后台指导教程](books/10-工作区与管理后台教程.md)",
        "- [全局符号索引](SYMBOLS.md)",
        "- [既有文档索引](resources.md)",
        "",
        "## 使用方式",
        "",
        "```powershell",
        ".venv\\Scripts\\python.exe knowledge/library/build.py",
        ".venv\\Scripts\\python.exe knowledge/library/cli.py search 检索",
        ".venv\\Scripts\\python.exe knowledge/library/cli.py serve --port 28700",
        "```",
        "",
        "浏览器打开 `http://127.0.0.1:28700/`；Agent 使用 REST 或 MCP，见 `knowledge/AGENT_GUIDE.md`。",
    ]
    (KNOWLEDGE / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_db(records: list[dict[str, Any]], existing: list[dict[str, Any]], books_list: list[dict[str, Any]], symbols_by_doc: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = libdb.connect(DB_PATH)
    libdb.init(conn)
    libdb.reset(conn)
    for rec in records:
        libdb.insert_document(conn, rec)
        for sym in symbols_by_doc.get(rec["path"], []):
            libdb.insert_symbol(conn, rec["path"], sym)
    for rec in existing + books_list:
        libdb.insert_document(conn, rec)
    for rec in records:
        for dep in rec["deps"]:
            libdb.insert_edge(conn, rec["path"], dep, "import")
        for test in rec["tests"]:
            libdb.insert_edge(conn, rec["path"], test, "tested_by")
    # Existing reports: link by source path references to product modules is
    # intentionally not guessed; they remain searchable resources.
    # Commit the document batch before rebuilding FTS. Keeping both in one
    # transaction can exceed SQLite's temporary-file limits on large catalogs
    # and surfaces as the misleading "unable to open database file".
    conn.commit()
    libdb.rebuild_fts(conn)
    stats = libdb.stats(conn)
    libdb.set_meta(conn, "generated_at", datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"))
    libdb.set_meta(conn, "stats", stats)
    libdb.set_meta(conn, "generator", "knowledge/library/build.py")
    conn.commit()
    libdb.close(conn)
    return stats


def write_manifest(records: list[dict[str, Any]], existing: list[dict[str, Any]], books_list: list[dict[str, Any]], stats: dict[str, Any]) -> None:
    manifest = {
        "project": "dsh-mnemosyne",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "documents": {
            "components": len(records),
            "existing_docs": len(existing),
            "books": len(books_list),
        },
        "stats": stats,
        "roots": {
            "catalog": "catalog/",
            "books": "books/",
            "database": "library.db",
            "index": "INDEX.md",
        },
    }
    (KNOWLEDGE / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> int:
    KNOWLEDGE.mkdir(parents=True, exist_ok=True)
    BOOKS.mkdir(parents=True, exist_ok=True)
    CATALOG.mkdir(parents=True, exist_ok=True)
    records, symbols_by_doc = make_doc_records()
    existing = existing_docs()
    books_list = books()
    write_catalog(records)
    write_symbols_index(records, symbols_by_doc)
    copy_doc_assets()
    write_resources_index(existing)
    write_index(records, existing, books_list)
    stats = build_db(records, existing, books_list, symbols_by_doc)
    write_manifest(records, existing, books_list, stats)
    print(json.dumps({
        "catalog": len(records),
        "existing_docs": len(existing),
        "books": len(books_list),
        "db": str(DB_PATH),
        "stats": stats,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
