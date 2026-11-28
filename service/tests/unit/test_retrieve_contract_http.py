# -*- coding: utf-8 -*-
"""Raw REST retrieval contract. context_usable must be present, not defaulted by the test."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database


class RetrieveContractHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())
        self.http = TestClient(create_app(self.svc, access_token="node-token"))
        self.store = ScenarioStore(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _agent(self, agent_id: str, banks: list[str]) -> str:
        register_agent(self.db, agent_id=agent_id, display_name=agent_id)
        issued = issue_grant(self.db, agent_id, permissions=["memory.read"], banks=banks)
        return str(issued["agent_token"])

    def _context(self, principal: str, *, banks: list[str], level: str = "minimal", scenario_id: str | None = None) -> str:
        if scenario_id is None:
            scenario_id = self.store.create_scenario(name="task", owner=principal, status="active")["scenario"]["id"]
        created = self.store.create_task_context(
            principal=principal,
            scenario_id=scenario_id,
            allowed_banks=banks,
            authorization_level=level,
        )
        return str(created["task_context"]["id"])

    def _retrieve(self, agent_id: str, token: str, task_id: str | None, **body):
        headers = {"X-Agent-Id": agent_id, "X-Agent-Token": token}
        payload = {"query": "契约记录", "force": True, "limit": 2}
        if task_id:
            payload["task_context_id"] = task_id
        payload.update(body)
        return self.http.post("/api/v1/retrieve", headers=headers, json=payload)

    def test_budget_block_sets_context_usable_false(self) -> None:
        self.svc.propose_memory(
            MemoryProposeIn(content="契约记录 " + ("字" * 400), type=MemoryType.SEMANTIC, status=MemoryStatus.ACTIVE)
        )
        response = self.http.post(
            "/api/v1/retrieve",
            headers={"Authorization": "Bearer node-token"},
            json={"query": "契约记录", "force": True, "token_budget": 1},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "CONTEXT_UNAVAILABLE")
        self.assertIn("context_usable", body)
        self.assertIs(body["context_usable"], False)
        self.assertEqual(body["count"], 0)
        self.assertEqual(body["token_estimate"], 0)
        self.assertEqual(body["brief"], "")

    def test_agent_task_context_is_bound_to_the_principal(self) -> None:
        token = self._agent("agent:owner", ["personal"])
        other = self._agent("agent:other", ["personal"])
        scenario = self.store.create_scenario(name="owner", owner="agent:owner", status="active")["scenario"]["id"]
        own = self._context("agent:owner", banks=["personal"], scenario_id=scenario)
        foreign = self._context("agent:other", banks=["personal"])
        revoked = self._context("agent:owner", banks=["personal"], level="revoked", scenario_id=scenario)
        shared = self._context("agent:owner", banks=["shared"], scenario_id=scenario)
        memory = self.svc.propose_memory(
            MemoryProposeIn(content="契约记录 铁锅", type=MemoryType.SEMANTIC, status=MemoryStatus.ACTIVE)
        )
        self.store.add_membership(scenario, memory.id, object_kind="Memory", status="confirmed")

        missing = self._retrieve("agent:owner", token, None)
        self.assertEqual(missing.status_code, 200)
        self.assertEqual(missing.json()["detail"], "scenario_required")
        self.assertIs(missing.json()["context_usable"], False)
        self.assertNotIn("scope", missing.json())

        stolen = self._retrieve("agent:owner", token, foreign)
        self.assertEqual(stolen.json()["detail"], "task_context_principal_mismatch")
        self.assertIs(stolen.json()["context_usable"], False)

        dead = self._retrieve("agent:owner", token, revoked)
        self.assertEqual(dead.json()["detail"], "task_context_revoked")
        self.assertIs(dead.json()["context_usable"], False)

        wrong_bank = self._retrieve("agent:owner", token, shared)
        self.assertEqual(wrong_bank.json()["detail"], "task_context_scope_mismatch")
        self.assertIs(wrong_bank.json()["context_usable"], False)

        allowed = self._retrieve("agent:owner", token, own)
        self.assertEqual(allowed.status_code, 200)
        self.assertNotIn(allowed.json().get("detail"), {"scenario_required", "task_context_principal_mismatch"})
        self.assertIn("context_usable", allowed.json())

        revoke_grant(self.db, "agent:owner", reason="audit")
        blocked = self._retrieve("agent:owner", token, own)
        self.assertEqual(blocked.status_code, 403)
        self.assertNotEqual(blocked.json().get("status"), "FOUND")

        other_token = other
        other_call = self._retrieve("agent:other", other_token, own)
        self.assertEqual(other_call.json()["detail"], "task_context_principal_mismatch")


if __name__ == "__main__":
    unittest.main()
