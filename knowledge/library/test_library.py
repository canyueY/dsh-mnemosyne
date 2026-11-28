"""Smoke tests for the knowledge-library DB layer.

Run:
    python knowledge/library/test_library.py
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import db  # noqa: E402


class LibrarySmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="mne-library-")
        self.path = Path(self.tmp.name) / "library.db"
        self.conn = db.connect(self.path)
        db.init(self.conn)
        db.reset(self.conn)
        db.insert_document(self.conn, {
            "path": "catalog/service/core/service.md",
            "title": "core.service",
            "kind": "service",
            "category": "service/core",
            "summary": "memory orchestration",
            "source": "service/src/cognitive_memory/core/service.py",
            "body": "# core.service\n\nmemory retrieval evidence",
        })
        db.insert_document(self.conn, {
            "path": "catalog/tests/test_service.md",
            "title": "test_service",
            "kind": "test",
            "category": "tests",
            "summary": "test service",
            "source": "service/tests/test_service.py",
            "body": "# test_service",
        })
        db.insert_symbol(self.conn, "catalog/service/core/service.md", {
            "name": "MemoryService.search",
            "kind": "method",
            "signature": "def search(query)",
            "line": 10,
        })
        db.insert_edge(self.conn, "catalog/service/core/service.md", "catalog/tests/test_service.md", "tested_by")
        self.conn.commit()
        db.rebuild_fts(self.conn)
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_search_and_symbols(self) -> None:
        rows = db.search(self.conn, "memory retrieval")
        self.assertTrue(rows)
        self.assertEqual(rows[0]["path"], "catalog/service/core/service.md")
        symbols = self.conn.execute("SELECT name FROM symbols").fetchall()
        self.assertEqual(symbols[0]["name"], "MemoryService.search")

    def test_analyze_graph_and_stats(self) -> None:
        result = db.analyze(self.conn, "catalog/service/core/service.md")
        self.assertTrue(result["ok"])
        self.assertEqual(result["tests"], ["catalog/tests/test_service.md"])
        graph = db.graph(self.conn, "catalog/service/core/service.md", depth=1)
        self.assertEqual(graph["root"], "catalog/service/core/service.md")
        self.assertTrue(graph["edges"])
        stats = db.stats(self.conn)
        self.assertEqual(stats["documents"], 2)


if __name__ == "__main__":
    unittest.main()
