# -*- coding: utf-8 -*-
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db as libdb

book = HERE.parent / "books" / "10-工作区与管理后台教程.md"
text = book.read_text(encoding="utf-8")
title_match = re.search(r"^#\s+(.+)$", text, re.M)
title = title_match.group(1).strip() if title_match else book.stem
summary = re.sub(r"^#.*$", "", text, flags=re.M)
summary = re.sub(r"\s+", " ", summary).strip()[:240]
path = "books/" + book.name
rec = {
    "path": path,
    "title": title,
    "kind": "book",
    "category": "books",
    "module": "",
    "summary": summary,
    "source": "",
    "body": text,
    "facts": {},
    "line_count": text.count("\n") + 1,
    "updated_at": "",
}
conn = libdb.connect(libdb.DB_PATH)
libdb.init(conn)
conn.execute("DELETE FROM documents WHERE path=?", (path,))
conn.execute("DELETE FROM documents_fts WHERE path=?", (path,))
libdb.insert_document(conn, rec)
conn.execute(
    "INSERT INTO documents_fts (path,title,body) VALUES (?,?,?)",
    (path, title, text),
)
n_books = conn.execute("SELECT COUNT(*) FROM documents WHERE kind='book'").fetchone()[0]
n_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
libdb.set_meta(conn, "generated_at_book10", "2026-11-10")
conn.commit()
hits = libdb.search(conn, "任务中心", limit=5)
libdb.close(conn)
print(json.dumps({"books": n_books, "documents": n_docs, "hits": [h["path"] for h in hits]}, ensure_ascii=False, indent=2))
