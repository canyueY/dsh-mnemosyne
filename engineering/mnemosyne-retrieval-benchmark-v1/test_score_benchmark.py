import unittest

from score_benchmark import load_benchmark, score_query, summarize


class BenchmarkTests(unittest.TestCase):
    def test_fixture_contract(self):
        data, _, _ = load_benchmark()
        self.assertEqual(len(data["queries"]), 158)

    def test_partial_recall_and_first_relevant_rank(self):
        row = score_query(
            {"expected_ids": ["left", "right"], "forbidden_ids": []},
            ["distractor", "left", "left", "irrelevant", "last", "right"],
        )
        self.assertEqual(row["recall_at_5"], 0.5)
        self.assertEqual(row["reciprocal_rank"], 0.5)
        self.assertEqual(row["hit"], True)
        self.assertEqual(row["all_expected_hit"], False)

    def test_negative_metrics_have_separate_denominators(self):
        old = score_query(
            {"type": "superseded_adversarial", "expected_ids": ["new"], "forbidden_ids": ["old"]},
            ["old", "new"],
        )
        unknown = score_query(
            {"type": "unseen_adversarial", "expected_ids": [], "forbidden_ids": []},
            ["unrelated"],
        )
        ambiguous = score_query(
            {"type": "insufficient_evidence", "expected_ids": [], "forbidden_ids": []}, []
        )
        summary = summarize([old, unknown, ambiguous])
        self.assertEqual(summary["old_fact_false_recall_rate"], 1)
        self.assertEqual(summary["unseen_false_answer_proxy_rate"], 1)
        self.assertEqual(summary["scored_queries"], 1)
        self.assertIsNone(ambiguous["recall_at_5"])


if __name__ == "__main__":
    unittest.main()
