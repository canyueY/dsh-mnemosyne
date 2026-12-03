# -*- coding: utf-8 -*-
"""GET /events/stream reads the real events columns and a stable cursor.

Agents do not receive payloads. The table has no bank column, so a repaired
query must not become a cross-bank feed.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context


def _insert(db, event_id: str, recorded_at: str, secret: str) -> None:
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO events(
              event_id, event_type, event_version, occurred_at, recorded_at,
              producer, correlation_id, causation_id, payload_version, payload_json
            ) VALUES (?, 'memory.captured', 1, ?, ?, 'test', NULL, NULL, 1, ?)
            """,
            (
                event_id,
                recorded_at,
                recorded_at,
                json.dumps({"text": secret}, ensure_ascii=False),
            ),
        )


def _ids(body: str) -> list[str]:
    found = []
    for line in body.splitlines():
        if not line.startswith("data: ") or line.startswith("data: {\"ok\""):
            continue
        payload = json.loads(line[len("data: "):])
        if "event_id" in payload:
            found.append(payload["event_id"])
            if "created_at" in payload:
                assert payload["created_at"] == payload["recorded_at"]
    return found


class EventStreamCursorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.client = TestClient(self.ctx.app)
        self.node = {"Authorization": "Bearer node-token"}
        self.secret = "跨Bank机密事件正文_LEAK_PROBE"

    def tearDown(self) -> None:
        self.ctx.db.close()
        self.tmp.cleanup()

    def test_reads_recorded_at_and_keeps_created_at_alias(self) -> None:
        _insert(self.ctx.db, "evt_a", "2026-11-13T00:00:00Z", self.secret)
        response = self.client.get("/api/v1/events/stream", headers=self.node)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("evt_a", _ids(response.text))
        self.assertIn(self.secret, response.text)
        self.assertIn("2026-11-13T00:00:00Z", response.text)

    def test_same_timestamp_cursor_does_not_skip_or_repeat(self) -> None:
        _insert(self.ctx.db, "evt_a", "2026-11-13T00:00:00Z", "one")
        _insert(self.ctx.db, "evt_b", "2026-11-13T00:00:00Z", "two")
        first = self.client.get("/api/v1/events/stream?limit=1", headers=self.node)
        self.assertEqual(_ids(first.text), ["evt_a"])
        second = self.client.get(
            "/api/v1/events/stream?limit=1&after=evt_a",
            headers=self.node,
        )
        self.assertEqual(_ids(second.text), ["evt_b"])
        again = self.client.get(
            "/api/v1/events/stream?after=evt_b",
            headers=self.node,
        )
        self.assertEqual(_ids(again.text), [])
        self.assertIn('"ok": true', again.text)

    def test_page_boundary_continues_without_duplicating(self) -> None:
        _insert(self.ctx.db, "evt_a", "2026-11-13T00:00:00Z", "a")
        _insert(self.ctx.db, "evt_b", "2026-11-13T00:00:01Z", "b")
        _insert(self.ctx.db, "evt_c", "2026-11-13T00:00:02Z", "c")
        page = self.client.get("/api/v1/events/stream?limit=2", headers=self.node)
        self.assertEqual(_ids(page.text), ["evt_a", "evt_b"])
        nxt = self.client.get("/api/v1/events/stream?limit=2&after=evt_b", headers=self.node)
        self.assertEqual(_ids(nxt.text), ["evt_c"])

    def test_unknown_cursor_is_not_an_empty_success(self) -> None:
        response = self.client.get("/api/v1/events/stream?after=evt_missing", headers=self.node)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"]["code"], "event_cursor_unknown")
        self.assertNotIn("event: done", response.text)

    def test_query_failure_is_not_an_empty_success(self) -> None:
        with self.ctx.db.transaction() as conn:
            conn.execute("ALTER TABLE events RENAME TO events_hidden")
        try:
            response = self.client.get("/api/v1/events/stream", headers=self.node)
        finally:
            with self.ctx.db.transaction() as conn:
                conn.execute("ALTER TABLE events_hidden RENAME TO events")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"]["code"], "event_query_failed")
        self.assertNotIn('"ok": true', response.text)

    def test_agent_cannot_read_event_payloads(self) -> None:
        _insert(self.ctx.db, "evt_secret", "2026-11-13T00:00:00Z", self.secret)
        registered = self.client.post(
            "/api/v1/agents/register",
            headers=self.node,
            json={"agent_id": "agent:reader", "display_name": "reader"},
        )
        self.assertEqual(registered.status_code, 200, registered.text)
        granted = self.client.post(
            "/api/v1/agents/agent:reader/grants",
            headers=self.node,
            json={"permissions": ["memory.read", "memory.write"], "banks": ["personal", "projects"]},
        )
        self.assertEqual(granted.status_code, 200, granted.text)
        denied = self.client.get(
            "/api/v1/events/stream",
            headers={
                "X-Agent-Id": "agent:reader",
                "X-Agent-Token": granted.json()["agent_token"],
            },
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["detail"]["code"], "node_admin_required")
        self.assertNotIn(self.secret, denied.text)
