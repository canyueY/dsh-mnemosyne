# -*- coding: utf-8 -*-
import unittest

from cognitive_memory.retrieval.scene import rank_scene, resolve_scene


class SceneTests(unittest.TestCase):
    def test_kitchen_lifts_cookware_without_rewriting_base_score(self) -> None:
        scene, error = resolve_scene("kitchen", "kitchen-v1")
        self.assertIsNone(error)
        items = [
            {"id": "car", "content": "汽车轮胎", "score": {"total": 0.5, "R": 0.5}, "fusion_score": 0.5},
            {"id": "pan", "content": "铁锅和砧板", "score": {"total": 0.5, "R": 0.5}, "fusion_score": 0.5},
        ]
        ranked = rank_scene(items, scene)
        self.assertEqual([item["id"] for item in ranked], ["pan", "car"])
        self.assertEqual(ranked[0]["score"]["total"], 0.5)
        self.assertGreater(ranked[0]["scene_ranking"]["final_score"], ranked[1]["scene_ranking"]["final_score"])

    def test_unknown_scene_and_bad_version_do_not_swap_quietly(self) -> None:
        scene, error = resolve_scene("office", None)
        self.assertIsNone(scene)
        self.assertEqual(error, "unknown_scene")
        scene, error = resolve_scene("kitchen", "kitchen-v9")
        self.assertIsNone(scene)
        self.assertEqual(error, "scene_version_mismatch")

    def test_ambiguous_and_absent_scene_stay_neutral(self) -> None:
        scene, _ = resolve_scene("kitchen")
        items = [{"id": "mix", "content": "锅和汽车", "score": {"total": 0.9}, "fusion_score": 0.4}]
        ranked = rank_scene(items, scene)
        self.assertEqual(ranked[0]["scene_ranking"]["alignment"], 0.0)
        self.assertEqual(ranked[0]["scene_ranking"]["reason"], "ambiguous")
        neutral = rank_scene(
            [
                {"id": "low", "content": "普通笔记甲", "score": {"total": 0.9}, "fusion_score": 0.2},
                {"id": "high", "content": "普通笔记乙", "score": {"total": 0.1}, "fusion_score": 0.8},
            ],
            scene,
        )
        self.assertEqual([item["id"] for item in neutral], ["high", "low"])
        self.assertEqual(neutral[0]["scene_ranking"]["alignment"], 0.0)
        empty, error = resolve_scene(None)
        self.assertIsNone(empty)
        self.assertIsNone(error)


class SceneRetrieveRegressionTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        from pathlib import Path

        from cognitive_memory.core.service import MemoryService
        from cognitive_memory.events.bus import EventBus
        from cognitive_memory.storage.db import Database

        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _propose(self, content: str, **metadata: object) -> None:
        from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType

        self.svc.propose_memory(
            MemoryProposeIn(
                content=content,
                type=MemoryType.SEMANTIC,
                status=MemoryStatus.ACTIVE,
                metadata=dict(metadata),
            )
        )

    def test_kitchen_limit_one_keeps_the_pan_ahead_of_the_car(self) -> None:
        from cognitive_memory.retrieval.pipeline import run_retrieve

        self._propose("交通记录 红色汽车轮胎")
        self._propose("交通记录 铁锅和砧板")
        narrow = run_retrieve(self.svc, query="交通记录", force=True, limit=1, scene_id="kitchen")
        wide = run_retrieve(self.svc, query="交通记录", force=True, limit=2, scene_id="kitchen")
        self.assertEqual(narrow["count"], 1)
        self.assertIn("锅", narrow["items"][0]["content"])
        self.assertIn("锅", narrow["brief"])
        self.assertEqual(wide["items"][0]["id"], narrow["items"][0]["id"])
        self.assertEqual(narrow["fragments"][0]["id"], narrow["items"][0]["id"])

    def test_neutral_kitchen_keeps_fusion_order(self) -> None:
        from cognitive_memory.retrieval.pipeline import run_retrieve

        self._propose("甲记录 普通笔记甲")
        self._propose("甲记录 普通笔记乙")
        plain = run_retrieve(self.svc, query="甲记录", force=True, limit=2)
        kitchen = run_retrieve(self.svc, query="甲记录", force=True, limit=2, scene_id="kitchen")
        self.assertEqual([item["id"] for item in kitchen["items"]], [item["id"] for item in plain["items"]])

    def test_context_budget_and_labels(self) -> None:
        from cognitive_memory.retrieval.pipeline import run_retrieve

        self._propose("假设记录 " + ("字" * 400), epistemic="generated", negated=True)
        packed = run_retrieve(self.svc, query="假设记录", force=True, limit=2, token_budget=1)
        self.assertEqual(packed["status"], "CONTEXT_UNAVAILABLE")
        self.assertEqual(packed["detail"], "budget_insufficient")
        self.assertEqual(packed["context_status"], "unavailable")
        self.assertFalse(packed["retrieval_ready"])
        self.assertEqual(packed["count"], 0)
        self.assertEqual(packed["items"], [])
        self.assertEqual(packed["fragments"], [])
        self.assertEqual(packed["brief"], "")
        self.assertEqual(packed["token_estimate"], 0)
        self.assertIn("context_usable", packed)
        self.assertIs(packed["context_usable"], False)
        shown = run_retrieve(self.svc, query="假设记录", force=True, limit=2, token_budget=1200)
        frag = shown["fragments"][0]
        self.assertEqual(frag["epistemic_status"], "hypothesis")
        self.assertIn("negated", frag["tags"])
        self.assertLessEqual(shown["token_estimate"], 1200)


if __name__ == "__main__":
    unittest.main()
