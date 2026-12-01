# -*- coding: utf-8 -*-
"""kitchen-v1 condition matrix. Cells that are not asserted stay uncovered."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent
from cognitive_memory.retrieval.packing import pack_snapshot
from cognitive_memory.retrieval.pipeline import run_retrieve
from cognitive_memory.retrieval.scene import accept_scene, resolve_scene
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.sdk.client import MnemosyneClient
from cognitive_memory.storage.db import Database


def _iso(delta_hours: int) -> str:
    moment = datetime.now(timezone.utc) + timedelta(hours=delta_hours)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class KitchenMatrixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _add(self, content: str, **kwargs) -> str:
        body = MemoryProposeIn(content=content, type=MemoryType.SEMANTIC, status=MemoryStatus.ACTIVE, **kwargs)
        return self.svc.propose_memory(body).id

    def test_scene_identity_version_and_fallback(self) -> None:
        self._add("交通记录 红色汽车轮胎")
        self._add("交通记录 铁锅和砧板")
        plain = run_retrieve(self.svc, query="交通记录", force=True, limit=2)
        unknown = run_retrieve(self.svc, query="交通记录", force=True, limit=2, scene_id="office")
        kitchen = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen")
        pinned = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen", scene_version="kitchen-v1")
        missing = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen", scene_version="kitchen-v9")
        self.assertEqual([item["id"] for item in unknown["items"]], [item["id"] for item in plain["items"]])
        self.assertEqual(unknown["trace"]["scene"]["error"], "unknown_scene")
        self.assertIsNone(plain["scene_id"])
        self.assertIsNone(unknown["scene_id"])
        self.assertEqual(kitchen["scene_id"], "kitchen")
        self.assertEqual(kitchen["scene_version"], "kitchen-v1")
        self.assertEqual(pinned["scene_id"], "kitchen")
        self.assertIsNone(missing["scene_id"])
        self.assertFalse(any(item.get("scene_ranking") for item in unknown["items"]))
        self.assertIn("锅", kitchen["items"][0]["content"])
        self.assertIn("锅", kitchen["brief"])
        self.assertEqual(kitchen["fragments"][0]["id"], kitchen["items"][0]["id"])
        self.assertEqual(pinned["items"][0]["id"], kitchen["items"][0]["id"])
        self.assertEqual(missing["status"], "FAILED")
        self.assertEqual(missing["detail"], "scene_version_mismatch")
        self.assertIs(missing["context_usable"], False)
        plain_by_id = {item["id"]: item["score"] for item in plain["items"]}
        for item in kitchen["items"]:
            for key in ("total", "R", "T", "S", "E"):
                self.assertEqual(item["score"][key], plain_by_id[item["id"]][key])

    def test_neutral_conflict_and_labels_do_not_become_facts(self) -> None:
        neutral = run_retrieve(self.svc, query="甲记录", force=True, limit=2)
        self._add("甲记录 普通笔记甲")
        self._add("甲记录 普通笔记乙")
        self._add("甲记录 锅和汽车")
        again = run_retrieve(self.svc, query="甲记录", force=True, limit=3)
        kitchen = run_retrieve(self.svc, query="甲记录", force=True, limit=3, scene_id="kitchen")
        mixed = next(item for item in kitchen["items"] if "锅和汽车" in item["content"])
        self.assertEqual(mixed["scene_ranking"]["reason"], "ambiguous")
        self.assertEqual(mixed["scene_ranking"]["alignment"], 0.0)
        plain_ids = [item["id"] for item in run_retrieve(self.svc, query="甲记录", force=True, limit=2, scene_id="kitchen")["items"] if "普通" in item["content"]]
        self.assertEqual(plain_ids, [item["id"] for item in again["items"] if "普通" in item["content"]][: len(plain_ids)])
        self.assertEqual(neutral["count"], 0)
        labeled = self._add("假设记录 也许是锅", metadata={"epistemic": "generated", "negated": True})
        future = self._add("标签记录 铁锅", expires_at=_iso(48))
        shown = run_retrieve(self.svc, query="假设记录", force=True, limit=1, scene_id="kitchen")
        tagged = run_retrieve(self.svc, query="标签记录", force=True, limit=1, scene_id="kitchen")
        self.assertEqual(shown["fragments"][0]["epistemic_status"], "hypothesis")
        self.assertIn("negated", shown["fragments"][0]["tags"])
        self.assertIn("expiry", tagged["fragments"][0]["tags"])
        self.assertNotEqual(shown["items"][0].get("truth_status"), "verified")
        self.assertEqual(labeled and future and tagged["items"][0]["id"], future)

    def test_assist_fusion_depth_and_current_expiry(self) -> None:
        self._add("交通记录 红色汽车轮胎")
        self._add("交通记录 铁锅和砧板")
        assisted = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen", semantic_assist=True)
        plain = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen", semantic_assist=False)
        self.assertIn("锅", assisted["items"][0]["content"])
        self.assertEqual(plain["items"][0]["id"], assisted["items"][0]["id"])
        self.assertIn("fusion_rrf", {row["name"] for row in assisted["trace"]["channels"]})
        self.assertIn("total", assisted["items"][0]["score"])
        self.assertNotEqual(assisted["items"][0]["scene_ranking"]["final_score"], assisted["items"][0]["score"]["total"])
        remembered = run_retrieve(self.svc, query="你还记得交通记录里的锅和汽车", limit=1, scene_id="kitchen")
        self.assertEqual(remembered["plan"]["depth"], "normal")
        self.assertIn("锅", remembered["items"][0]["content"])
        self._add("zzexpire 铁锅", expires_at=_iso(-5))
        deepened = run_retrieve(self.svc, query="改了 zzexpire", mode="current", scene_id="kitchen")
        self.assertTrue(deepened["trace"]["deepened"])
        self.assertEqual(deepened["plan"]["depth"], "deep")
        self.assertTrue(all("zzexpire" not in item["content"] for item in deepened["items"]))
        self.assertIs(deepened["context_usable"], False)

    def test_budget_shapes_and_counterevidence(self) -> None:
        packed = pack_snapshot(
            [
                {"id": "long", "type": "note", "content": "长" * 200},
                {"id": "short", "type": "note", "content": "短锅"},
            ],
            token_budget=40,
        )
        self.assertEqual([item["id"] for item in packed["fragments"]], ["short"])
        self.assertLessEqual(packed["token_estimate"], 40)
        self._add("预算记录 " + ("字" * 300))
        blocked = run_retrieve(self.svc, query="预算记录", force=True, token_budget=0)
        self.assertEqual(blocked["status"], "CONTEXT_UNAVAILABLE")
        self.assertEqual(blocked["brief"], "")
        self.assertEqual(blocked["count"], 0)
        self.assertEqual(blocked["token_estimate"], 0)
        self._add("反证记录 铁锅")
        for index in range(4):
            self._add(f"反证记录 反例{index}", metadata={"role": "counter"})
        checked = run_retrieve(self.svc, query="反证记录", force=True, limit=8, scene_id="kitchen")
        self.assertIn("锅", checked["items"][0]["content"])
        self.assertEqual(checked["status"], "PARTIAL")
        self.assertTrue(checked["fusion"]["notes"]["counterevidence_independent"])
        self.assertIn("counterevidence_unchecked", checked["fusion"]["reason_codes"])
        self.assertGreaterEqual(len(checked["fusion"]["counterevidence_unchecked"]), 1)
        self.assertTrue(all(item.get("metadata", {}).get("role") != "counter" for item in checked["items"]))

    def test_illegal_scene_config_falls_back_whole(self) -> None:
        import cognitive_memory.retrieval.scene as scene_mod

        original = dict(scene_mod.KITCHEN_V1)
        self._add("交通记录 铁锅")
        self._add("交通记录 汽车")
        baseline = run_retrieve(self.svc, query="交通记录", force=True, limit=2)
        try:
            for bad in (
                {**original, "alpha": float("nan")},
                {**original, "alpha": float("inf")},
                {**original, "alpha": 0.5},
                {**original, "positive_features": []},
                {**original, "max_candidates": 0},
                {**original, "weight": 1},
            ):
                scene_mod.KITCHEN_V1 = bad
                rejected, error = resolve_scene("kitchen")
                self.assertIsNone(rejected)
                self.assertEqual(error, "invalid_scene")
            scene_mod.KITCHEN_V1 = {**original, "alpha": float("nan")}
            fallen = run_retrieve(self.svc, query="交通记录", force=True, limit=2, scene_id="kitchen")
        finally:
            scene_mod.KITCHEN_V1 = original
        self.assertEqual(fallen["trace"]["scene"]["error"], "invalid_scene")
        self.assertEqual([item["id"] for item in fallen["items"]], [item["id"] for item in baseline["items"]])
        self.assertIsNone(fallen["items"][0].get("scene_ranking"))
        accepted, ok = accept_scene(original)
        self.assertIsNone(ok)
        self.assertEqual(accepted["revision"], "kitchen-v1")

    def test_partial_bank_intersection_and_gate(self) -> None:
        http = TestClient(create_app(self.svc, access_token="node-token"))
        register_agent(self.db, agent_id="agent:overlap", display_name="overlap")
        token = issue_grant(
            self.db, "agent:overlap", permissions=["memory.read"], banks=["personal", "shared"]
        )["agent_token"]
        store = ScenarioStore(self.db)
        scenario = store.create_scenario(name="overlap", owner="agent:overlap", status="active")["scenario"]["id"]
        context = store.create_task_context(
            principal="agent:overlap",
            scenario_id=scenario,
            allowed_banks=["shared", "public"],
        )["task_context"]["id"]
        personal = self._add("交集记录 个人汽车", bank_id="personal")
        shared = self._add("交集记录 共享铁锅", bank_id="shared")
        store.add_membership(scenario, personal, object_kind="Memory", status="confirmed")
        store.add_membership(scenario, shared, object_kind="Memory", status="confirmed")
        response = http.post(
            "/api/v1/retrieve",
            headers={"X-Agent-Id": "agent:overlap", "X-Agent-Token": token},
            json={"query": "交集记录", "force": True, "limit": 4, "scene_id": "kitchen", "task_context_id": context},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        ids = [item["id"] for item in body["items"]]
        fragment_ids = [item["id"] for item in body["fragments"]]
        self.assertEqual(ids, [shared])
        self.assertEqual(fragment_ids, [shared])
        self.assertIn("铁锅", body["brief"])
        self.assertNotIn("个人汽车", body["brief"])
        self.assertIs(body["context_usable"], True)

        denied = self._add("门禁记录 另一口铁锅")
        kept = self._add("门禁记录 保留铁锅")
        store.add_membership(scenario, denied, object_kind="Memory", status="confirmed")
        store.add_membership(scenario, kept, object_kind="Memory", status="confirmed")
        narrowed = store.create_task_context(
            principal="agent:overlap",
            scenario_id=scenario,
            allowed_banks=["personal", "shared"],
            memory_denylist=[denied],
        )["task_context"]["id"]
        gated = http.post(
            "/api/v1/retrieve",
            headers={"X-Agent-Id": "agent:overlap", "X-Agent-Token": token},
            json={"query": "门禁记录", "force": True, "limit": 4, "task_context_id": narrowed},
        )
        gated_body = gated.json()
        self.assertNotIn(denied, [item["id"] for item in gated_body["items"]])
        self.assertIn(kept, [item["id"] for item in gated_body["fragments"]])

    def test_python_sdk_forwards_scene_to_the_same_result(self) -> None:
        self._add("交通记录 铁锅和砧板")
        self._add("交通记录 汽车轮胎")
        http = TestClient(create_app(self.svc, access_token="node-token"))
        client = MnemosyneClient("http://test", "node-token", session=http)
        out = client.retrieve("交通记录", force=True, limit=1, scene_id="kitchen", scene_version="kitchen-v1")
        self.assertIn("锅", out["brief"])
        self.assertEqual(out["scene_id"], "kitchen")
        self.assertEqual(out["scene_version"], "kitchen-v1")
        self.assertEqual(out["count"], 1)
        self.assertIs(out["context_usable"], True)


if __name__ == "__main__":
    unittest.main()
