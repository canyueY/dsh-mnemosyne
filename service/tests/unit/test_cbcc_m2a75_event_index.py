# -*- coding: utf-8 -*-
"""The recorded_at index serves the stream cursor and is not used by federation scans."""
from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context


UNREAD = """
SELECT event_id FROM events NOT INDEXED
WHERE event_type IN (
  'tms.dependency.created', 'tms.dependency.changed', 'tms.dependency.invalidated',
  'tms.belief.recomputed', 'tms.belief.recompute_requested'
)
AND NOT EXISTS (
  SELECT 1 FROM federation_inbox
  WHERE federation_inbox.event_id = events.event_id
    AND federation_inbox.consumer_bank_id = ?
)
AND (
  json_extract(payload_json, '$.consumer_bank_id') IS NULL
  OR json_extract(payload_json, '$.consumer_bank_id') = ?
)
ORDER BY recorded_at, event_id
"""


class EventIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.addCleanup(self.ctx.db.close)
        self.db = self.ctx.db
        lowered = str(self.db.path).lower()
        self.assertNotIn("mnemosyne memory bank", lowered)
        self.assertNotIn("production-backup", lowered)
        self.assertEqual(int(self.db.connect().execute("PRAGMA synchronous").fetchone()[0]), 2)
        self.assertEqual(str(self.db.connect().execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")

    def _plan(self, sql: str, params: tuple = ()) -> str:
        rows = self.db.connect().execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
        return "\n".join(" ".join(str(col) for col in row) for row in rows)

    def test_stream_uses_recorded_index_and_federation_scan_does_not(self) -> None:
        present = self.db.connect().execute(
            "SELECT 1 FROM sqlite_master WHERE type='index' AND name='idx_events_recorded'"
        ).fetchone()
        self.assertIsNotNone(present)
        stream = self._plan(
            """
            SELECT event_id FROM events
            WHERE recorded_at > ? OR (recorded_at = ? AND event_id > ?)
            ORDER BY recorded_at ASC, event_id ASC
            LIMIT 50
            """,
            ("", "", ""),
        )
        self.assertIn("idx_events_recorded", stream)
        self.assertNotIn("USE TEMP B-TREE FOR ORDER BY", stream)
        unread = self._plan(UNREAD, ("bank-b", "bank-b"))
        self.assertIn("SCAN events", unread)
        self.assertNotIn("idx_events_recorded", unread)

    def test_same_timestamp_cursor_does_not_skip_or_repeat(self) -> None:
        with self.db.transaction() as conn:
            for n in range(5):
                conn.execute(
                    """
                    INSERT INTO events(
                      event_id, event_type, event_version, occurred_at, recorded_at,
                      producer, payload_version, payload_json
                    ) VALUES (?, 'memory.observed', 1, '2026-11-14T00:00:00Z', '2026-11-14T00:00:00Z',
                             'bench', 1, '{}')
                    """,
                    (f"evt-{n}",),
                )
        conn = self.db.connect()
        seen = []
        recorded, event_id = "", ""
        while True:
            rows = conn.execute(
                """
                SELECT event_id, recorded_at FROM events
                WHERE recorded_at > ? OR (recorded_at = ? AND event_id > ?)
                ORDER BY recorded_at ASC, event_id ASC
                LIMIT 2
                """,
                (recorded, recorded, event_id),
            ).fetchall()
            if not rows:
                break
            seen.extend(row["event_id"] for row in rows)
            recorded, event_id = rows[-1]["recorded_at"], rows[-1]["event_id"]
        self.assertEqual(seen, [f"evt-{n}" for n in range(5)])
        self.assertEqual(len(seen), len(set(seen)))

    def test_checkpoint_while_a_reader_holds_a_frame(self) -> None:
        raw = sqlite3.connect(self.db.path, timeout=5)
        self.addCleanup(raw.close)
        raw.execute("BEGIN IMMEDIATE")
        raw.execute(
            """
            INSERT INTO events(
              event_id, event_type, event_version, occurred_at, recorded_at,
              producer, payload_version, payload_json
            ) VALUES ('evt-open', 'memory.observed', 1, '2026-11-14T00:00:01Z', '2026-11-14T00:00:01Z',
                     'bench', 1, '{}')
            """
        )
        reader = sqlite3.connect(self.db.path, timeout=5)
        self.addCleanup(reader.close)
        reader.execute("BEGIN")
        reader.execute("SELECT event_id FROM events LIMIT 1").fetchall()
        checker = sqlite3.connect(self.db.path, timeout=1)
        self.addCleanup(checker.close)
        blocked = False
        try:
            restart = checker.execute("PRAGMA wal_checkpoint(RESTART)").fetchone()
            truncate = checker.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            blocked = int(restart[0]) > 0 or int(truncate[0]) > 0
        except sqlite3.OperationalError as exc:
            blocked = "locked" in str(exc).lower()
        self.assertTrue(blocked)
        reader.commit()
        raw.commit()
        released = checker.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        self.assertEqual(int(released[0]), 0)
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(str(self.db.connect().execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")
