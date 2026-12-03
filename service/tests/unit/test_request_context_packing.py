# -*- coding: utf-8 -*-
import unittest

from cognitive_memory.context.request import request_context
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.retrieval.packing import pack_snapshot


class PackingTests(unittest.TestCase):
    def test_order_and_tokens_follow_the_given_snapshot(self) -> None:
        one = pack_snapshot(
            [{"id": "a", "type": "note", "content": "alpha"}],
        )
        packed = pack_snapshot(
            [
                {"id": "a", "type": "note", "content": "alpha"},
                {"id": "b", "type": "note", "content": "beta beta"},
            ],
            token_budget=one["token_estimate"],
        )
        self.assertEqual([frag["id"] for frag in packed["fragments"]], ["a"])
        self.assertEqual(packed["token_estimate"], one["token_estimate"])
        self.assertIn("仅供参考", packed["brief"])
        self.assertNotIn("beta", packed["brief"])

    def test_budget_rejects_an_item_that_does_not_fit(self) -> None:
        packed = pack_snapshot(
            [{"id": "huge", "type": "note", "content": "字" * 200}],
            token_budget=1,
        )
        self.assertEqual(packed["fragments"], [])
        self.assertEqual(packed["token_estimate"], 0)
        self.assertEqual(packed["reason_codes"], ["budget_insufficient"])

    def test_generated_and_negated_labels_survive_packing(self) -> None:
        packed = pack_snapshot(
            [
                {
                    "id": "g",
                    "type": "note",
                    "content": "也许如此",
                    "truth_status": "unverified_record",
                    "metadata": {"epistemic": "generated", "negated": True},
                }
            ]
        )
        frag = packed["fragments"][0]
        self.assertEqual(frag["epistemic_status"], "hypothesis")
        self.assertIn("negated", frag["tags"])
        self.assertIn("hypothesis", frag["tags"])

    def test_request_context_keeps_resolved_permission(self) -> None:
        ctx = request_context(
            AccessContext(kind="agent", actor_id="agent:a", banks=["personal"], permissions=["memory.read"]),
            request_id="req-1",
            task_context_id="task-1",
            experience_refs=["exp-1"],
            strategy_refs=["stg-1"],
        )
        self.assertEqual(ctx.permission, "memory.read")
        self.assertEqual(ctx.experience_refs, ("exp-1",))
        self.assertTrue(ctx.to_dict()["client_permissions_ignored"])


if __name__ == "__main__":
    unittest.main()
