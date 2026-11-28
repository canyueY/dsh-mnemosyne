# -*- coding: utf-8 -*-
import unittest

from cognitive_memory.sdk.client import normalize_retrieval


class RetrievalContractTests(unittest.TestCase):
    def test_budget_exhaustion_uses_zero_and_empty_string(self) -> None:
        out = normalize_retrieval(
            {
                "status": "CONTEXT_UNAVAILABLE",
                "brief": None,
                "count": None,
                "token_estimate": None,
                "retrieval_ready": True,
                "items": [{"id": "kept"}],
            }
        )
        self.assertEqual(out["brief"], "")
        self.assertEqual(out["count"], 0)
        self.assertEqual(out["token_estimate"], 0)
        self.assertEqual(out["items"], [])
        self.assertFalse(out["retrieval_ready"])
        self.assertFalse(out["context_usable"])
        self.assertEqual(out["detail"], "budget_insufficient")
        self.assertEqual(out["context_status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
