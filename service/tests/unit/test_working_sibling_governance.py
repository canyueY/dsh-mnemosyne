# -*- coding: utf-8 -*-
"""F3：自动 working 副本必须继承派生记忆的失效/过期（fail-closed）。"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import (
    MemoryProposeIn,
    MemoryStatus,
    MemoryType,
    MemoryUpdateIn,
    ObservationIn,
    SearchQuery,
    SourceKind,
)
from cognitive_memory.events.bus import EventBus
from cognitive_memory.storage.db import Database


class WorkingSiblingGovernanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.db.ensure_schema()
        self.svc = MemoryService(self.db, EventBus())

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _capture(self, content: str = "用户说：我临时借用朋友的账号。") -> str:
        return self.svc.capture_observation(
            ObservationIn(source_kind=SourceKind.USER_STATEMENT, content=content)
        ).id

    def _working(self, oid: str) -> dict:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM memories WHERE type='working' AND json_extract(metadata_json,'$.from_observation')=?",
                (oid,),
            ).fetchone()
        self.assertIsNotNone(row)
        return dict(row)

    def test_expiry_propagates_at_propose_and_historical_inspectable(self) -> None:
        oid = self._capture()
        self.svc.propose_memory(MemoryProposeIn(
            content="用户临时借用朋友的账号", source_ids=[oid],
            expires_at="2020-01-01T00:00:00Z",
        ))
        wm = self._working(oid)
        self.assertEqual(wm["expires_at"], "2020-01-01T00:00:00Z")
        current = self.svc.search(SearchQuery(query="借用账号", mode="current"))
        self.assertFalse(any("借用" in m.content for m in current))
        historical = self.svc.search(SearchQuery(query="借用账号", mode="historical"))
        self.assertTrue(any("借用" in m.content for m in historical))

    def test_invalidation_cascades_to_working(self) -> None:
        oid = self._capture("用户说：我住在广州。")
        mem = self.svc.propose_memory(MemoryProposeIn(content="用户住在广州", source_ids=[oid]))
        self.svc.update_memory(mem.id, MemoryUpdateIn(status=MemoryStatus.INVALIDATED))
        self.assertEqual(self._working(oid)["status"], "invalidated")
        hits = self.svc.search(SearchQuery(query="广州"))
        self.assertFalse(any("广州" in m.content for m in hits))

    def test_hard_forget_cascades_to_working(self) -> None:
        oid = self._capture("用户说：我住在广州。")
        mem = self.svc.propose_memory(MemoryProposeIn(content="用户住在广州", source_ids=[oid]))
        self.svc.forget_memory(mem.id, hard=True)
        self.assertEqual(self._working(oid)["status"], "invalidated")

    def test_earliest_expiry_wins_and_not_loosened(self) -> None:
        oid = self._capture()
        self.svc.propose_memory(MemoryProposeIn(
            content="用户临时借用朋友的账号", source_ids=[oid],
            expires_at="2020-06-01T00:00:00Z",
        ))
        self.svc.propose_memory(MemoryProposeIn(
            content="用户借用账号另有用途", source_ids=[oid],
            expires_at="2020-01-01T00:00:00Z",
        ))
        self.assertEqual(self._working(oid)["expires_at"], "2020-01-01T00:00:00Z")
        mem = self.svc.propose_memory(MemoryProposeIn(content="用户借用账号补充", source_ids=[oid]))
        self.svc.update_memory(mem.id, MemoryUpdateIn(expires_at="2030-01-01T00:00:00Z"))
        self.assertEqual(self._working(oid)["expires_at"], "2020-01-01T00:00:00Z")

    def test_plain_update_does_not_touch_working(self) -> None:
        oid = self._capture()
        mem = self.svc.propose_memory(MemoryProposeIn(content="用户临时借用朋友的账号", source_ids=[oid]))
        self.svc.update_memory(mem.id, MemoryUpdateIn(content="用户临时借用朋友的账号（改）"))
        wm = self._working(oid)
        self.assertEqual(wm["status"], "active")
        self.assertIsNone(wm["expires_at"])

    def test_revival_is_not_automatic(self) -> None:
        oid = self._capture("用户说：我住在广州。")
        mem = self.svc.propose_memory(MemoryProposeIn(content="用户住在广州", source_ids=[oid]))
        self.svc.update_memory(mem.id, MemoryUpdateIn(status=MemoryStatus.INVALIDATED))
        self.svc.update_memory(mem.id, MemoryUpdateIn(status=MemoryStatus.CANDIDATE))
        self.assertEqual(self._working(oid)["status"], "invalidated")


if __name__ == "__main__":
    unittest.main()