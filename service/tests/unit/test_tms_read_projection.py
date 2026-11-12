# -*- coding: utf-8 -*-
"""P1.2: a read projection must separate invisible, refuted, and unjudged.

Internal propagate() still uses IN/OUT/UNKNOWN. These tests only cover the
principal-scoped read. They do not assign a bank to Knowledge nodes.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.identity.grants import revoke_grant
from cognitive_memory.judgment.truth_value import TruthValue
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.authorize import TmsAuthzError
from cognitive_memory.tms.engine import TruthMaintenanceEngine
from cognitive_memory.tms.models import BeliefStatus
from tests.support import seed_evidence
from tests.unit.test_tms_propagate_authz import _agent, _claim


def _no_leak(belief, *forbidden: str) -> None:
    blob = " ".join(
        [
            belief.status.value,
            " ".join(belief.reason_codes),
            " ".join(belief.supporting_justification_ids),
        ]
    )
    for token in forbidden:
        if token and token in blob:
            raise AssertionError(f"{token} leaked into {belief.model_dump(mode='json')}")


class ProjectionSemanticsTests(unittest.TestCase):
    def test_hidden_and_premise_is_unknown_not_out(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("visible", TruthValue.TRUE)
        engine.set_premise_truth("hidden", TruthValue.TRUE)
        engine.add_justification("claim", ["visible", "hidden"], kind="support")
        engine.propagate(["visible", "hidden", "claim"])
        projected = engine.projected_belief("claim", {"visible"})
        self.assertEqual(engine.belief("claim").status, BeliefStatus.IN)
        self.assertEqual(projected.status, BeliefStatus.UNKNOWN)
        self.assertEqual(projected.reason_codes, ["unknown", "premise_unavailable"])

    def test_hidden_and_does_not_kill_a_visible_or_path(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("visible", TruthValue.TRUE)
        engine.set_premise_truth("hidden", TruthValue.TRUE)
        engine.add_justification("claim", ["visible", "hidden"], kind="support")
        visible_path = engine.add_justification("claim", ["visible"], kind="support")
        engine.propagate(["visible", "hidden", "claim"])
        projected = engine.projected_belief("claim", {"visible"})
        self.assertEqual(projected.status, BeliefStatus.IN)
        self.assertEqual(projected.supporting_justification_ids, [visible_path.justification_id])

    def test_visible_contradiction_is_out(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("support", TruthValue.TRUE)
        engine.set_premise_truth("counter", TruthValue.TRUE)
        engine.add_justification("claim", ["support"], kind="support")
        engine.add_justification("claim", ["counter"], kind="contradict")
        engine.propagate(["support", "counter", "claim"])
        projected = engine.projected_belief("claim", {"support", "counter"})
        self.assertEqual(projected.status, BeliefStatus.OUT)
        self.assertEqual(projected.reason_codes, ["out", "contradict"])
        self.assertEqual(engine.belief("claim").status, BeliefStatus.OUT)

    def test_hidden_contradiction_cannot_produce_out(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("support", TruthValue.TRUE)
        engine.set_premise_truth("hidden_counter", TruthValue.TRUE)
        visible_path = engine.add_justification("claim", ["support"], kind="support")
        engine.add_justification("claim", ["support", "hidden_counter"], kind="contradict")
        engine.propagate(["support", "hidden_counter", "claim"])
        self.assertEqual(engine.belief("claim").status, BeliefStatus.OUT)
        projected = engine.projected_belief("claim", {"support"})
        self.assertEqual(projected.status, BeliefStatus.IN)
        self.assertEqual(projected.supporting_justification_ids, [visible_path.justification_id])
        self.assertNotIn("contradict", projected.reason_codes)

    def test_only_a_hidden_contradiction_is_unavailable(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("hidden_counter", TruthValue.TRUE)
        engine.add_justification("claim", ["hidden_counter"], kind="contradict")
        engine.propagate(["hidden_counter", "claim"])
        projected = engine.projected_belief("claim", set())
        self.assertEqual(projected.status, BeliefStatus.UNKNOWN)
        self.assertIn("premise_unavailable", projected.reason_codes)
        self.assertNotEqual(projected.status, BeliefStatus.OUT)

    def test_insufficient_visible_support_is_not_a_refutation(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.set_premise_truth("weak", TruthValue.FALSE)
        engine.add_justification("claim", ["weak"], kind="support")
        engine.propagate(["weak", "claim"])
        self.assertEqual(engine.belief("claim").status, BeliefStatus.OUT)
        projected = engine.projected_belief("claim", {"weak"})
        self.assertEqual(projected.status, BeliefStatus.UNKNOWN)
        self.assertEqual(projected.reason_codes, ["unknown", "insufficient_support"])

    def test_empty_and_stays_vacuously_in(self) -> None:
        engine = TruthMaintenanceEngine()
        engine.add_justification("claim", [], kind="support")
        projected = engine.projected_belief("claim", set())
        self.assertEqual(projected.status, BeliefStatus.IN)


class ProjectionAccessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.store = ClaimStore(self.db)
        seed_evidence(self.db, "ev_alpha", bank="alpha")
        seed_evidence(self.db, "ev_beta", bank="beta")
        self.alpha = _claim(self.store, "我喜欢夜航星", "alpha")
        self.access, self.grant = _agent(self.db, ["alpha"])

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_revoked_read_does_not_leak_proof(self) -> None:
        engine = self.store.tms.engine
        engine.set_premise_truth("ev_alpha", TruthValue.TRUE)
        engine.set_premise_truth("ev_beta", TruthValue.TRUE)
        engine.add_justification(self.alpha, ["ev_alpha", "ev_beta"], kind="support")
        revoke_grant(self.db, self.access.actor_id, reason="p1.2")
        read = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["authz_revoked"])
        self.assertEqual(read.supporting_justification_ids, [])
        _no_leak(read, "ev_alpha", "ev_beta", "jst_")

    def test_other_bank_cannot_see_the_hidden_proof(self) -> None:
        engine = self.store.tms.engine
        engine.set_premise_truth("ev_alpha", TruthValue.TRUE)
        just = engine.add_justification(self.alpha, ["ev_alpha"], kind="support")
        foreign, _grant = _agent(self.db, ["beta"])
        read = self.store.tms.projected_for_access(self.alpha, foreign)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["unknown", "not_authorized"])
        self.assertEqual(read.supporting_justification_ids, [])
        _no_leak(read, "ev_alpha", just.justification_id)

    def test_same_bank_still_sees_a_visible_proof(self) -> None:
        engine = self.store.tms.engine
        engine.set_premise_truth("ev_alpha", TruthValue.TRUE)
        engine.set_premise_truth("ev_beta", TruthValue.TRUE)
        engine.add_justification(self.alpha, ["ev_alpha", "ev_beta"], kind="support")
        visible = engine.add_justification(self.alpha, ["ev_alpha"], kind="support")
        read = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(read.status, BeliefStatus.IN)
        self.assertEqual(read.supporting_justification_ids, [visible.justification_id])
        self.assertNotIn("ev_beta", read.reason_codes)

    def test_knowledge_without_a_bank_is_not_personal_and_not_out(self) -> None:
        now = "2026-11-12T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO knowledge_nodes (id, kind, name, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("kn_unscoped", "fact", "unscoped", now, now),
            )
        engine = self.store.tms.engine
        engine.set_premise_truth("ev_alpha", TruthValue.TRUE)
        just = engine.add_justification("kn_unscoped", ["ev_alpha"], kind="support")
        engine.propagate(["ev_alpha", "kn_unscoped"])
        self.assertEqual(engine.belief("kn_unscoped").status, BeliefStatus.IN)
        read = self.store.tms.projected_for_access("kn_unscoped", self.access)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["unknown", "ownership_unresolved"])
        self.assertEqual(read.supporting_justification_ids, [])
        _no_leak(read, "ev_alpha", just.justification_id, "personal")

    def test_unknown_node_is_not_converted_to_out(self) -> None:
        read = self.store.tms.projected_for_access("not-a-stored-object", self.access)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["unknown", "ownership_unresolved"])

    def test_submit_verified_projects_in_for_the_owning_bank(self) -> None:
        pack = self.store.submit_verified(self.alpha, evidence_refs=["ev_alpha"], actor="u")
        self.assertTrue(pack.get("ok"))
        self.assertEqual(self.store.tms.engine.belief(self.alpha).status, BeliefStatus.IN)
        read = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(read.status, BeliefStatus.IN)
        self.assertNotIn("premise_unavailable", read.reason_codes)
        self.assertNotIn("insufficient_support", read.reason_codes)

    def test_over_budget_propagate_does_not_replace_the_read(self) -> None:
        pack = self.store.submit_verified(self.alpha, evidence_refs=["ev_alpha"], actor="u")
        self.assertTrue(pack.get("ok"))
        before = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(before.status, BeliefStatus.IN)
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.access,
                [self.alpha],
                home_bank_id="alpha",
                max_nodes=0,
            )
        self.assertEqual(caught.exception.code, "budget_exceeded")
        after = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(after.status, BeliefStatus.IN)
        self.assertEqual(after.supporting_justification_ids, before.supporting_justification_ids)


class AdminReadTests(unittest.TestCase):
    def test_node_admin_still_reads_the_stored_engine_belief(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(tmp.name) / "memory.db")
        try:
            store = ClaimStore(db)
            seed_evidence(db, "ev_alpha", bank="alpha")
            claim_id = _claim(store, "我喜欢夜航星", "alpha")
            store.submit_verified(claim_id, evidence_refs=["ev_alpha"], actor="u")
            admin = AccessContext(kind="node", actor_id="node:admin")
            read = store.tms.projected_for_access(claim_id, admin)
            self.assertEqual(read.status, BeliefStatus.IN)
        finally:
            db.close()
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
