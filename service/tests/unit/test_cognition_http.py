import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.cognition.policy import load_cognition_policy
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.sdk.client import MnemosyneClient
from cognitive_memory.storage.db import Database


class CognitionHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())
        self.http = TestClient(create_app(self.svc, access_token="cognition-token"))
        self.headers = {"Authorization": "Bearer cognition-token"}

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_prediction_is_sealed_and_the_caller_cannot_declare_a_pass(self) -> None:
        created = self.http.post(
            "/api/v1/cognition/predictions",
            headers=self.headers,
            json={"target": "pan", "probability": 0.7, "metric": "brier", "calibration_version": "cal-1"},
        )
        self.assertEqual(created.status_code, 200)
        prediction_id = created.json()["prediction_id"]
        declared = self.http.post(
            f"/api/v1/cognition/predictions/{prediction_id}/outcomes",
            headers=self.headers,
            json={"passed": True, "value": 1},
        )
        self.assertEqual(declared.status_code, 400)
        scored = self.http.post(
            f"/api/v1/cognition/predictions/{prediction_id}/outcomes",
            headers=self.headers,
            json={"value": 0.2},
        )
        self.assertEqual(scored.status_code, 200)
        self.assertTrue(scored.json()["prediction_unchanged"])
        self.assertIsNone(scored.json()["error"]["claim_confidence"])

    def test_perception_without_a_provider_is_unavailable_and_patches_check_revision(self) -> None:
        missing = self.http.post(
            "/api/v1/cognition/perceptions",
            headers=self.headers,
            json={"media_refs": ["shot-1"]},
        )
        self.assertEqual(missing.status_code, 503)
        created = self.http.post(
            "/api/v1/cognition/perceptions",
            headers=self.headers,
            json={"text": "铁锅在灶台上。"},
        )
        self.assertEqual(created.status_code, 200)
        self.assertFalse(created.json()["automatic_perception"])
        run_id = created.json()["run_id"]
        fetched = self.http.get(f"/api/v1/cognition/perceptions/{run_id}", headers=self.headers)
        self.assertEqual(fetched.status_code, 200)
        conflict = self.http.post(
            f"/api/v1/cognition/perceptions/{run_id}/patches",
            headers=self.headers,
            json={"expected_revision": 9, "text": "新句子。"},
        )
        self.assertEqual(conflict.status_code, 409)
        patched = self.http.post(
            f"/api/v1/cognition/perceptions/{run_id}/patches",
            headers=self.headers,
            json={"expected_revision": 1, "text": "新句子。", "idempotency_key": "patch-1"},
        )
        self.assertEqual(patched.status_code, 200)
        again = self.http.post(
            f"/api/v1/cognition/perceptions/{run_id}/patches",
            headers=self.headers,
            json={"expected_revision": 1, "text": "另一句。", "idempotency_key": "patch-1"},
        )
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["run_id"], patched.json()["run_id"])
        self.assertTrue(again.json()["idempotent"])

    def test_demonstration_does_not_execute_without_a_tool_receipt(self) -> None:
        missing = self.http.post("/api/v1/cognition/demonstrations", headers=self.headers, json={})
        self.assertEqual(missing.status_code, 422)
        chosen = self.http.post(
            "/api/v1/cognition/demonstrations",
            headers=self.headers,
            json={"reason": "same task"},
        )
        self.assertEqual(chosen.status_code, 200)
        self.assertFalse(chosen.json()["authority_is_evidence"])
        stopped = self.http.post(
            "/api/v1/cognition/demonstrations/demo-1/reproduce",
            headers=self.headers,
            json={},
        )
        self.assertEqual(stopped.status_code, 403)
        blocked = self.http.post(
            "/api/v1/cognition/demonstrations/demo-1/reproduce",
            headers=self.headers,
            json={"skill": "pour", "authorized": True},
        )
        self.assertEqual(blocked.status_code, 503)
        self.assertFalse(blocked.json()["detail"]["executed"])
        forged = self.http.post(
            "/api/v1/cognition/demonstrations/demo-1/reproduce", headers=self.headers,
            json={"skill": "pour", "authorized": True, "tool_receipt": "I executed successfully"},
        )
        self.assertEqual(forged.status_code, 503)
        self.assertFalse(forged.json()["detail"]["executed"])

    def test_sdk_uses_the_same_routes_and_policy_is_not_shallow_memory(self) -> None:
        policy = load_cognition_policy()
        self.assertEqual(policy["resource"], "cognition_policy")
        self.assertFalse(policy["scene"]["infer_from_query"])
        self.assertNotIn("temporary_days", policy)
        client = MnemosyneClient("http://test", "cognition-token", session=self.http)
        created = client.register_prediction({"target": "sdk", "metric": "brier", "probability": 0.4})
        self.assertTrue(created["sealed"])
        with self.assertRaises(Exception) as raised:
            client.record_prediction_outcome(created["prediction_id"], {"passed": True, "value": 1})
        self.assertEqual(raised.exception.status_code, 400)
        perceived = client.create_perception({"text": "sdk-smoke", "scene_id": "kitchen"})
        self.assertFalse(perceived["automatic_perception"])
        fetched = client.get_perception(perceived["run_id"])
        self.assertTrue(fetched["ok"])

    def test_deferred_perception_returns_202_and_scenes_are_not_executable(self) -> None:
        deferred = self.http.post(
            "/api/v1/cognition/perceptions",
            headers=self.headers,
            json={"text": "later", "defer": True, "idempotency_key": "defer-1"},
        )
        self.assertEqual(deferred.status_code, 202)
        self.assertTrue(deferred.json()["deferred"])
        again = self.http.post(
            "/api/v1/cognition/perceptions",
            headers=self.headers,
            json={"text": "different", "defer": True, "idempotency_key": "defer-1"},
        )
        self.assertEqual(again.json()["run_id"], deferred.json()["run_id"])
        self.assertTrue(again.json()["payload_ignored"])
        scenes = self.http.get("/api/v1/cognition/scenes", headers=self.headers)
        self.assertEqual(scenes.status_code, 200)
        self.assertFalse(scenes.json()["executable"])
        self.assertFalse(scenes.json()["infer_from_query"])
        self.assertFalse(any(item == "scene_profile" for item in scenes.json()))
        self.assertEqual(self.http.app.state.cognition_cache.invalidate(permission_revision="node"), 1)

    def test_severe_outcome_queues_the_next_prediction_without_changing_the_first(self) -> None:
        created = self.http.post(
            "/api/v1/cognition/predictions",
            headers=self.headers,
            json={"target": "queue", "probability": 0.9, "metric": "brier"},
        )
        prediction_id = created.json()["prediction_id"]
        scored = self.http.post(
            f"/api/v1/cognition/predictions/{prediction_id}/outcomes",
            headers=self.headers,
            json={"value": 0.1},
        )
        self.assertEqual(scored.status_code, 200)
        self.assertTrue(scored.json()["queued"])
        self.assertTrue(scored.json()["prediction_unchanged"])
        self.assertTrue(scored.json()["compared_with_next"])
        self.assertNotEqual(scored.json()["next_prediction_id"], prediction_id)

    def test_retrieve_echoes_the_request_id_and_drops_a_scene_profile(self) -> None:
        from cognitive_memory.domain.models import RetrieveIn
        from cognitive_memory.retrieval.result import finalize_retrieval

        self.assertNotIn("scene_profile", RetrieveIn.model_fields)
        echoed = finalize_retrieval({"status": "FOUND", "items": [], "brief": "", "request": {"request_id": "req-1"}})
        self.assertEqual(echoed["request_id"], "req-1")
        response = self.http.post(
            "/api/v1/retrieve",
            headers={**self.headers, "X-Request-Id": "wheel-req"},
            json={"query": "empty", "scene_id": "kitchen", "scene_version": "kitchen-v1", "scene_profile": {"run": "no"}},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json().get("request_id"), "wheel-req")


if __name__ == "__main__":
    unittest.main()
