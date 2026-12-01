# -*- coding: utf-8 -*-
"""K1-A: one assertion subject per test. Scores, deepen, gold fields, illegal configs, banks."""
import copy
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent
from cognitive_memory.retrieval.pipeline import run_retrieve
from cognitive_memory.retrieval.scene import KITCHEN_V1, rank_scene
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database

FIXED_EXPIRY = "2099-01-01T00:00:00Z"
PAST_EXPIRY = "2000-01-01T00:00:00Z"
SCORE_KEYS = ("total", "R", "T", "S", "E")


def _business(pack: dict) -> dict:
    return {
        "status": pack["status"],
        "count": pack["count"],
        "brief": pack["brief"],
        "context_usable": pack["context_usable"],
        "token_estimate": pack["token_estimate"],
        "items": [
            {
                "id": item["id"],
                "content": item["content"],
                "status": item["status"],
                "score": {key: item["score"][key] for key in SCORE_KEYS},
            }
            for item in pack["items"]
        ],
        "fragments": [
            {
                "id": frag["id"],
                "content": frag["content"],
                "epistemic_status": frag["epistemic_status"],
                "tags": list(frag.get("tags") or []),
                "order": frag.get("order"),
            }
            for frag in pack["fragments"]
        ],
    }


class KitchenEvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())
        self._search = self.svc.search
        self.calls: list = []

        def wrapped(query):
            self.calls.append(query)
            return self._search(query)

        self.svc.search = wrapped  # type: ignore[method-assign]

    def tearDown(self) -> None:
        self.svc.search = self._search  # type: ignore[method-assign]
        self.db.close()
        self.tmp.cleanup()

    def _add(self, content: str, **kwargs) -> str:
        status = kwargs.pop("status", MemoryStatus.ACTIVE)
        return self.svc.propose_memory(
            MemoryProposeIn(content=content, type=MemoryType.SEMANTIC, status=status, **kwargs)
        ).id

    def test_scene_does_not_rewrite_score_components(self) -> None:
        pan = self._add("交通记录 铁锅和砧板", expires_at=FIXED_EXPIRY)
        car = self._add("交通记录 红色汽车轮胎", expires_at=FIXED_EXPIRY)
        plain = run_retrieve(self.svc, query="交通记录", force=True, limit=2)
        kitchen = run_retrieve(self.svc, query="交通记录", force=True, limit=2, scene_id="kitchen")
        plain_scores = {item["id"]: item["score"] for item in plain["items"]}
        self.assertEqual(kitchen["items"][0]["id"], pan)
        self.assertEqual(kitchen["items"][1]["id"], car)
        for item in kitchen["items"]:
            for key in SCORE_KEYS:
                self.assertEqual(item["score"][key], plain_scores[item["id"]][key])
        source = [
            {"id": "car", "content": "汽车", "score": {"total": 0.4, "R": 0.4, "T": 0, "S": 0, "E": 0}, "fusion_score": 0.2},
            {"id": "pan", "content": "铁锅", "score": {"total": 0.9, "R": 0.9, "T": 0, "S": 0, "E": 0}, "fusion_score": 0.2},
        ]
        before = copy.deepcopy(source)
        ranked = rank_scene(source, KITCHEN_V1)
        self.assertEqual([item["id"] for item in ranked], ["pan", "car"])
        for item in ranked:
            original = next(row for row in before if row["id"] == item["id"])
            observed = {key: value for key, value in item.items() if key != "scene_ranking"}
            self.assertEqual(observed, original)

    def test_normal_deepen_returns_the_pan_on_the_second_search(self) -> None:
        for index in range(3):
            self._add(f"你还记得上个月 zznormal 你还记得上个月 zznormal {index}", expires_at=PAST_EXPIRY)
        pan = self._add("你还记得上个月 zznormal 铁锅", expires_at=FIXED_EXPIRY)
        car = self._add("你还记得上个月 zznormal 汽车", expires_at=FIXED_EXPIRY)
        out = run_retrieve(self.svc, query="你还记得上个月 zznormal", limit=1, mode="current", scene_id="kitchen")
        self.assertEqual(out["plan"]["depth"], "normal")
        self.assertGreaterEqual(len(self.calls), 2)
        self.assertGreater(self.calls[1].limit, self.calls[0].limit)
        self.assertGreaterEqual(out["trace"]["scene"]["pool"], 2)
        self.assertEqual(out["items"][0]["id"], pan)
        self.assertIn("铁锅", out["brief"])
        self.assertNotIn(car, {item["id"] for item in out["items"]})
        self.assertTrue(all(item["expires_at"] != PAST_EXPIRY for item in out["items"]))
        self.assertNotIn("zznormal 你还记得上个月 zznormal", out["brief"])

    def test_deep_deepen_returns_the_pan_on_the_second_search(self) -> None:
        for index in range(36):
            self._add(f"改了 zzdeep 改了 zzdeep {index}", expires_at=PAST_EXPIRY)
        pan = self._add("改了 zzdeep 铁锅", expires_at=FIXED_EXPIRY)
        self._add("改了 zzdeep 汽车", expires_at=FIXED_EXPIRY)
        out = run_retrieve(self.svc, query="改了 zzdeep", limit=1, mode="current", scene_id="kitchen")
        self.assertEqual(out["plan"]["depth"], "deep")
        self.assertGreaterEqual(len(self.calls), 2)
        self.assertGreater(self.calls[1].limit, self.calls[0].limit)
        self.assertEqual(out["items"][0]["id"], pan)
        self.assertIn("铁锅", out["brief"])
        self.assertTrue(all(PAST_EXPIRY != item.get("expires_at") for item in out["items"]))

    def test_expired_rows_stay_out_when_deepen_finds_only_them(self) -> None:
        self._add("改了 zzold 铁锅", expires_at=PAST_EXPIRY)
        out = run_retrieve(self.svc, query="改了 zzold", mode="current", scene_id="kitchen")
        self.assertEqual(out["plan"]["depth"], "deep")
        self.assertGreaterEqual(len(self.calls), 2)
        self.assertEqual(out["items"], [])
        self.assertEqual(out["fragments"], [])
        self.assertEqual(out["brief"], "")
        self.assertIs(out["context_usable"], False)

    def test_unknown_scene_matches_default_business_fields(self) -> None:
        self._add("金样记录 铁锅", expires_at=FIXED_EXPIRY, metadata={"epistemic": "generated", "negated": True})
        plain = run_retrieve(self.svc, query="金样记录", force=True, limit=2)
        unknown = run_retrieve(self.svc, query="金样记录", force=True, limit=2, scene_id="office")
        self.assertEqual(_business(plain), _business(unknown))
        self.assertIn("hypothesis", plain["fragments"][0]["tags"])
        self.assertIn("negated", plain["fragments"][0]["tags"])
        self.assertIs(plain["context_usable"], True)

    def test_each_illegal_scene_config_falls_back_in_retrieve(self) -> None:
        import cognitive_memory.retrieval.scene as scene_mod

        self._add("交通记录 铁锅", expires_at=FIXED_EXPIRY)
        self._add("交通记录 汽车", expires_at=FIXED_EXPIRY)
        original = dict(scene_mod.KITCHEN_V1)
        baseline = _business(run_retrieve(self.svc, query="交通记录", force=True, limit=2))
        variants = (
            {**original, "alpha": float("nan")},
            {**original, "alpha": float("inf")},
            {**original, "alpha": 0.5},
            {**original, "positive_features": []},
            {**original, "max_candidates": 0},
            {**original, "weight": 1},
        )
        try:
            for bad in variants:
                scene_mod.KITCHEN_V1 = bad
                fallen = run_retrieve(self.svc, query="交通记录", force=True, limit=2, scene_id="kitchen")
                self.assertEqual(fallen["trace"]["scene"]["error"], "invalid_scene")
                self.assertFalse(any(item.get("scene_ranking") for item in fallen["items"]))
                self.assertEqual(_business(fallen), baseline)
        finally:
            scene_mod.KITCHEN_V1 = original

    def test_bank_intersection_keeps_only_the_overlap(self) -> None:
        http = TestClient(create_app(self.svc, access_token="node-token"))
        register_agent(self.db, agent_id="agent:banks", display_name="banks")
        token = issue_grant(
            self.db, "agent:banks", permissions=["memory.read"], banks=["personal", "shared"]
        )["agent_token"]
        store = ScenarioStore(self.db)
        scenario = store.create_scenario(name="banks", owner="agent:banks", status="active")["scenario"]["id"]
        context = store.create_task_context(
            principal="agent:banks",
            scenario_id=scenario,
            allowed_banks=["shared", "public"],
        )["task_context"]["id"]
        rows = {
            "grant_only": self._add("相同铁锅 仅授权", bank_id="personal"),
            "context_only": self._add("相同铁锅 仅上下文", bank_id="public"),
            "both": self._add("相同铁锅 交集", bank_id="shared"),
            "neither": self._add("相同铁锅 都无权", bank_id="projects"),
        }
        denied = self._add("相同铁锅 交集", bank_id="shared")
        for memory_id in [*rows.values(), denied]:
            store.add_membership(scenario, memory_id, object_kind="Memory", status="confirmed")
        narrowed = store.create_task_context(
            principal="agent:banks",
            scenario_id=scenario,
            allowed_banks=["shared", "public"],
            memory_denylist=[denied],
        )["task_context"]["id"]
        response = http.post(
            "/api/v1/retrieve",
            headers={"X-Agent-Id": "agent:banks", "X-Agent-Token": token},
            json={"query": "相同铁锅", "force": True, "limit": 8, "scene_id": "kitchen", "task_context_id": narrowed},
        )
        body = response.json()
        ids = [item["id"] for item in body["items"]]
        fragment_ids = [item["id"] for item in body["fragments"]]
        self.assertEqual(ids, [rows["both"]])
        self.assertEqual(fragment_ids, [rows["both"]])
        self.assertIn("交集", body["brief"])
        for absent in ("仅授权", "仅上下文", "都无权"):
            self.assertNotIn(absent, body["brief"])
        self.assertNotIn(denied, ids)

    def test_invalidated_memory_is_absent_from_kitchen_output(self) -> None:
        kept = self._add("失效记录 铁锅", expires_at=FIXED_EXPIRY)
        self._add("失效记录 汽车", expires_at=FIXED_EXPIRY, status=MemoryStatus.INVALIDATED)
        out = run_retrieve(self.svc, query="失效记录", force=True, limit=4, scene_id="kitchen")
        self.assertEqual([item["id"] for item in out["items"]], [kept])
        self.assertIn("铁锅", out["brief"])
        self.assertNotIn("汽车", out["brief"])
        self.assertEqual([frag["id"] for frag in out["fragments"]], [kept])

    def test_repeat_after_membership_withdraw_is_not_cached(self) -> None:
        http = TestClient(create_app(self.svc, access_token="node-token"))
        register_agent(self.db, agent_id="agent:repeat", display_name="repeat")
        token = issue_grant(self.db, "agent:repeat", permissions=["memory.read"], banks=["personal"])["agent_token"]
        store = ScenarioStore(self.db)
        scenario = store.create_scenario(name="repeat", owner="agent:repeat", status="active")["scenario"]["id"]
        context = store.create_task_context(
            principal="agent:repeat", scenario_id=scenario, allowed_banks=["personal"]
        )["task_context"]["id"]
        memory_id = self._add("重复记录 铁锅", expires_at=FIXED_EXPIRY)
        store.add_membership(scenario, memory_id, object_kind="Memory", status="confirmed")
        headers = {"X-Agent-Id": "agent:repeat", "X-Agent-Token": token}
        payload = {"query": "重复记录", "force": True, "limit": 2, "scene_id": "kitchen", "task_context_id": context}
        first = http.post("/api/v1/retrieve", headers=headers, json=payload).json()
        self.assertEqual([item["id"] for item in first["items"]], [memory_id])
        searches_before = len(self.calls)
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE scenario_memberships SET status='rejected' WHERE scenario_id=? AND object_id=?",
                (scenario, memory_id),
            )
        second = http.post("/api/v1/retrieve", headers=headers, json=payload).json()
        self.assertEqual(second["items"], [])
        self.assertEqual(second["fragments"], [])
        self.assertNotIn("铁锅", second["brief"])
        self.assertGreater(len(self.calls), searches_before)


if __name__ == "__main__":
    unittest.main()
