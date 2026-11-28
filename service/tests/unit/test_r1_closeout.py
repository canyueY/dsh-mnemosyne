# -*- coding: utf-8 -*-
"""Isolated receipts for the R1 cases that still lacked an assertion."""

from __future__ import annotations

import importlib
import json
import os
import sqlite3
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path
from unittest import mock

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.cognition.schema_evolution import ACCOMMODATION, ASSIMILATION, classify_evolution
from cognitive_memory.context.request import redact_log_text, request_context
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryType, MemoryUpdateIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.mcp.server import _dispatch
from cognitive_memory.jobs.dispatcher import BackgroundRuntime
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.memory.shallow import policy
from cognitive_memory.metacognition.loop import cycle_review
from cognitive_memory.metacognition.store import MetacogStore
from cognitive_memory.retrieval.pipeline import run_retrieve
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database
from cognitive_memory.storage.paths import copy_memory_bank, default_data_root, ensure_layout
from cognitive_memory.storage.startup_mode import StartupReadOnlyError


class R1CloseoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_cycle_review_once_budget_and_cancel(self) -> None:
        store = MetacogStore(self.db)
        for _ in range(2):
            store.create_experience({"goal": "same-goal", "outcome_status": "failed"}, actor="tester")
        first = cycle_review(store, actor="tester", min_cluster=2, limit=40)
        second = cycle_review(store, actor="tester", min_cluster=2, limit=40)
        self.assertEqual(len(first["hypotheses"]), 1)
        self.assertEqual(second["hypotheses"], [])
        self.assertFalse(first["strategy_activated"])
        self.assertEqual(len(store.list_hypotheses(limit=20)), 1)
        runtime = BackgroundRuntime(self.db, EventBus(), self.svc)
        runtime._stop.set()
        cancelled = runtime.maybe_cycle_review()
        self.assertEqual(cancelled["detail"], "cancelled")
        self.assertFalse(cancelled["strategy_activated"])
        runtime._stop.clear()
        exhausted = runtime.maybe_cycle_review(limit=0)
        self.assertEqual(exhausted["detail"], "budget_exhausted")
        self.assertEqual(KnowledgeStore(self.db).list(), [])

    def test_activation_refuses_missing_unverified_and_no_evidence(self) -> None:
        knowledge = KnowledgeStore(self.db)
        bare = knowledge.propose(kind="rule_knowledge", name="bare")
        refused = knowledge.set_status(bare["knowledge"]["id"], "active")
        self.assertFalse(refused["ok"])
        self.assertEqual(knowledge.get(bare["knowledge"]["id"])["status"], "proposed")
        missing = knowledge.propose(kind="rule_knowledge", name="missing", claim_ids=["claim-missing"])
        missing_out = knowledge.set_status(missing["knowledge"]["id"], "active")
        self.assertEqual(missing_out["detail"], "knowledge_claims_missing")
        self.assertEqual(knowledge.get(missing["knowledge"]["id"])["status"], "proposed")
        claim = ClaimStore(self.db).propose_from_text("灶台是热的")
        unverified = knowledge.propose(kind="claim_knowledge", name="unverified", claim_ids=[claim["claim"]["id"]])
        unverified_out = knowledge.set_status(unverified["knowledge"]["id"], "active")
        self.assertIn(unverified_out["detail"], {"knowledge_requires_evidence", "knowledge_requires_verified_claims"})
        self.assertEqual(knowledge.get(unverified["knowledge"]["id"])["status"], "proposed")

    def test_bank_env_beats_legacy_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bank = Path(tmp) / "BankA"
            with mock.patch.dict(os.environ, {"MNEMOSYNE_MEMORY_BANK": str(bank), "DSH_MEMORY_DATA_DIR": str(Path(tmp) / "legacy")}):
                self.assertEqual(default_data_root(), bank.resolve())

    def test_forged_role_cannot_widen_and_logs_are_redacted(self) -> None:
        access = AccessContext(kind="agent", actor_id="agent:real", banks=["personal"], permissions=["memory.read"])
        ctx = request_context(access, request_id="req-kept")
        self.assertEqual(ctx.request_id, "req-kept")
        self.assertNotEqual(ctx.permission, "memory.write")
        self.assertTrue(ctx.to_dict()["client_permissions_ignored"])
        forged = {"principal": "agent:forged", "authorization_level": "admin"}
        denial = ScenarioStore(self.db).bind_task_context(access, forged)
        self.assertEqual(denial, "task_context_principal_mismatch")
        self.assertNotIn("s3cret-token", redact_log_text("Authorization: Bearer s3cret-token req-kept"))
        self.assertIn("req-kept", redact_log_text("request req-kept"))

    def test_boundary_change_is_not_assimilation(self) -> None:
        self.assertEqual(classify_evolution(supporting_count=4, counter_count=0, applicability_changed=True), ACCOMMODATION)
        self.assertEqual(classify_evolution(supporting_count=4, counter_count=0, applicability_changed=False), ASSIMILATION)
        sid = self.svc.store_cognitive_schema({"name": "边界", "confidence": None, "evidence": {"supporting": ["m1"]}})
        evolved = __import__("cognitive_memory.cognition.schema_evolution", fromlist=["evolve_schema"]).evolve_schema(
            self.svc, sid, supporting=["m2", "m3"], applicability={"domain": "kitchen"}, confirm=False
        )
        self.assertEqual(evolved["mode"], ACCOMMODATION)
        self.assertIsNone(self.svc.get_cognitive_schema(sid)["confidence"])

    def test_null_confidence_round_trip(self) -> None:
        sid = self.svc.store_cognitive_schema({"name": "未校准", "confidence": None, "repetition": 3})
        loaded = self.svc.get_cognitive_schema(sid)
        self.assertIsNone(loaded["confidence"])
        self.assertEqual(loaded["repetition"], 3)
        with self.db.exclusive() as conn:
            column = conn.execute("SELECT confidence FROM cognitive_schemas WHERE id=?", (sid,)).fetchone()[0]
        self.assertIsNone(column)

    def test_idempotent_propose_and_version_conflict(self) -> None:
        body = MemoryProposeIn(type=MemoryType.SEMANTIC, content="一次写入", idempotency_key="run-1")
        first = self.svc.propose_memory(body)
        second = self.svc.propose_memory(body)
        self.assertEqual(first.id, second.id)
        with self.db.exclusive() as conn:
            count = conn.execute("SELECT COUNT(*) FROM memories WHERE content=?", ("一次写入",)).fetchone()[0]
        self.assertEqual(count, 1)
        claim = ClaimStore(self.db).propose_from_text("锅在灶台上")
        conflict = ClaimStore(self.db).transition(
            claim["claim"]["id"], "supported", reason="stale", expected_version=claim["claim"]["version"] + 9
        )
        self.assertEqual(conflict["detail"], "version_conflict")
        self.assertEqual(ClaimStore(self.db).get(claim["claim"]["id"])["lifecycle"], "proposed")
        from fastapi.testclient import TestClient
        from cognitive_memory.api.app import create_app

        http = TestClient(create_app(self.svc, access_token="closeout-token"))
        response = http.post(
            f"/api/v1/claims/{claim['claim']['id']}/transition",
            headers={"Authorization": "Bearer closeout-token"},
            json={"target_status": "supported", "reason": "stale", "expected_version": claim["claim"]["version"] + 9},
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(ClaimStore(self.db).get(claim["claim"]["id"])["lifecycle"], "proposed")

    def test_scene_echo_and_provider_failure(self) -> None:
        self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="交通记录 铁锅"))
        found = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen", scene_version="kitchen-v1")
        self.assertEqual(found["scene_id"], "kitchen")
        self.assertEqual(found["fragments"][0]["id"], found["items"][0]["id"])

        def boom(*_args, **_kwargs):
            raise RuntimeError("provider down")

        with mock.patch("cognitive_memory.retrieval.semantic_sidepath.assist_rerank", boom):
            failed = run_retrieve(self.svc, query="交通记录", force=True, limit=1, semantic_assist=True)
        self.assertEqual(failed["status"], "FAILED")
        self.assertFalse(failed["retrieval_ready"])

    def test_empty_repeat_old_and_newer_schema(self) -> None:
        self.db.ensure_schema()
        self.assertEqual(self.db.ensure_schema(), [])
        self.db.close()
        path = Path(self.tmp.name) / "memory.db"
        conn = sqlite3.connect(path)
        conn.execute("DELETE FROM schema_migrations WHERE id='038_schema_confidence_nullable'")
        conn.commit()
        conn.close()
        again = Database(path)
        try:
            done = again.ensure_schema()
            self.assertIn("038_schema_confidence_nullable", done)
            again.close()
            conn = sqlite3.connect(path)
            conn.execute("INSERT INTO schema_migrations(id, applied_at) VALUES ('999_future', '1970-01-01T00:00:00Z')")
            conn.commit()
            conn.close()
            newer = Database(path)
            with self.assertRaises(StartupReadOnlyError):
                newer.ensure_schema()
        finally:
            again.close()

    def test_restore_keeps_grant_row(self) -> None:
        self.db.close()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src-bank"
            dst = Path(tmp) / "dst-bank"
            ensure_layout(src)
            source_db = src / "data" / "memory.db"
            origin = Path(self.tmp.name) / "memory.db"
            source_db.write_bytes(origin.read_bytes())
            conn = sqlite3.connect(source_db)
            columns = conn.execute("PRAGMA table_info(agent_grants)").fetchall()
            payload = {}
            for row in columns:
                name, notnull, default = row[1], row[3], row[4]
                if name == "id":
                    payload[name] = "grant-1"
                elif name == "agent_id":
                    payload[name] = "agent:kept"
                elif name == "token_hash":
                    payload[name] = "hash"
                elif name.endswith("_json"):
                    payload[name] = "[]" if "permission" in name or "bank" in name else "{}"
                elif notnull and default is None:
                    payload[name] = "x"
            names = list(payload)
            conn.execute(
                f"INSERT INTO agent_grants({','.join(names)}) VALUES ({','.join('?' for _ in names)})",
                tuple(payload[name] for name in names),
            )
            conn.commit()
            conn.close()
            copied = copy_memory_bank(src, dst)
            self.assertTrue(copied["ok"], copied)
            restored = sqlite3.connect(dst / "data" / "memory.db")
            found = restored.execute("SELECT agent_id FROM agent_grants WHERE id='grant-1'").fetchone()
            restored.close()
            self.assertEqual(found[0], "agent:kept")

    def test_rest_mcp_and_sdk_share_one_result(self) -> None:
        self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="交通记录 铁锅", bank_id="personal"))
        from fastapi.testclient import TestClient
        from cognitive_memory.api.app import create_app
        from cognitive_memory.sdk.client import MnemosyneClient

        http = TestClient(create_app(self.svc, access_token="closeout-token"))
        client = MnemosyneClient("http://test", "closeout-token", session=http)
        rest = client.retrieve("交通记录", force=True, limit=1, scene_id="kitchen", scene_version="kitchen-v1")
        mcp = _dispatch(self.svc, "memory_retrieve", {
            "query": "交通记录",
            "force": True,
            "limit": 1,
            "scene_id": "kitchen",
            "scene_version": "kitchen-v1",
            "banks": ["shared"],
            "role": "admin",
        })
        for key in ("status", "brief", "count", "scene_id", "scene_version", "context_usable"):
            self.assertEqual(mcp[key], rest[key])
        self.assertEqual([item["id"] for item in mcp["items"]], [item["id"] for item in rest["items"]])
        self.assertTrue(mcp["client_permissions_ignored"])
        self.assertEqual(mcp["scene_id"], "kitchen")
        mismatched = _dispatch(self.svc, "memory_retrieve", {
            "query": "交通记录", "force": True, "scene_id": "kitchen", "scene_version": "kitchen-v9",
        })
        self.assertEqual(mismatched["status"], "FAILED")
        self.assertEqual(mismatched["detail"], "scene_version_mismatch")

    def test_changes_are_rechecked(self) -> None:
        from fastapi.testclient import TestClient
        from cognitive_memory.api.app import create_app

        memory = self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="时效记录 铁锅"))
        visible = run_retrieve(self.svc, query="时效记录", force=True, limit=2, mode="current")
        self.assertEqual([item["id"] for item in visible["items"]], [memory.id])
        self.svc.update_memory(memory.id, MemoryUpdateIn(expires_at="2000-01-01T00:00:00Z"))
        expired = run_retrieve(self.svc, query="时效记录", force=True, limit=2, mode="current")
        self.assertEqual(expired["items"], [])
        other = self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="分库记录 铁锅", bank_id="knowledge"))
        personal = run_retrieve(self.svc, query="分库记录", force=True, limit=4, banks=["personal"])
        self.assertNotIn(other.id, [item["id"] for item in personal["items"]])
        for index in range(4):
            self.svc.propose_memory(MemoryProposeIn(
                type=MemoryType.SEMANTIC, content=f"反证记录 反例{index}", metadata={"role": "counter"},
            ))
        self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="反证记录 灶台铁锅"))
        countered = run_retrieve(self.svc, query="反证记录", force=True, limit=4, scene_id="kitchen")
        self.assertEqual(countered["status"], "PARTIAL")
        http = TestClient(create_app(self.svc, access_token="closeout-token"))
        register_agent(self.db, agent_id="agent:recheck", display_name="recheck")
        token = issue_grant(self.db, "agent:recheck", permissions=["memory.read"], banks=["personal"])["agent_token"]
        store = ScenarioStore(self.db)
        scenario = store.create_scenario(name="recheck", owner="agent:recheck", status="active")["scenario"]["id"]
        context = store.create_task_context(
            principal="agent:recheck", scenario_id=scenario, allowed_banks=["personal"]
        )["task_context"]["id"]
        kept = self.svc.propose_memory(MemoryProposeIn(type=MemoryType.SEMANTIC, content="撤回记录 铁锅"))
        store.add_membership(scenario, kept.id, object_kind="Memory", status="confirmed")
        headers = {"X-Agent-Id": "agent:recheck", "X-Agent-Token": token}
        body = {"query": "撤回记录", "force": True, "limit": 2, "task_context_id": context}
        first = http.post("/api/v1/retrieve", headers=headers, json=body)
        self.assertEqual(first.status_code, 200)
        self.assertEqual([item["id"] for item in first.json()["items"]], [kept.id])
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE scenario_memberships SET status='rejected' WHERE scenario_id=? AND object_id=?",
                (scenario, kept.id),
            )
        second = http.post("/api/v1/retrieve", headers=headers, json=body)
        self.assertEqual(second.json()["items"], [])
        revoke_grant(self.db, "agent:recheck", reason="withdrawn")
        denied = http.post("/api/v1/retrieve", headers=headers, json=body)
        self.assertEqual(denied.status_code, 403)
        self.assertNotIn("铁锅", denied.text)

    def test_skill_contracts_and_package_hygiene(self) -> None:
        raw = json.loads(files("cognitive_memory").joinpath("resources/skill_contracts.json").read_text(encoding="utf-8"))
        self.assertEqual(len(raw["skills"]), 17)
        for item in raw["skills"]:
            for key in ("id", "entry", "permission", "failure", "test", "minimum_profile"):
                self.assertIn(key, item)
            if item["status"] == "present":
                module_name, _, attr = str(item["entry"]).rpartition(".")
                module = importlib.import_module(module_name)
                self.assertTrue(hasattr(module, attr))
        loaded = policy()
        self.assertLess(loaded["temporary_days"], loaded["prompt_until_days"])
        root = files("cognitive_memory").joinpath("resources")
        for item in root.iterdir():
            self.assertNotEqual(item.name, "memory.db")
            if item.is_file() and item.name.endswith((".json", ".md")):
                text = item.read_text(encoding="utf-8")
                self.assertNotIn("Bearer ", text)
                self.assertNotIn("DSH_MEMORY_TOKEN=", text)


if __name__ == "__main__":
    unittest.main()
