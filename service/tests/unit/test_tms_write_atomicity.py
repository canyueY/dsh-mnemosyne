# -*- coding: utf-8 -*-
"""TMS writes commit only after propagation succeeds.

A failed recompute leaves no partial justification or terminal OUT.
A revoked evidence row stays revoked. Its old IN is not served as a current fact.
"""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.models import BeliefStatus
from tests.support import seed_evidence
from tests.unit.test_tms_propagate_authz import _agent, _claim


def _count(db: Database, table: str) -> int:
    with db.exclusive() as conn:
        row = conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()
    return int(row["n"])


def _belief_status(db: Database, node_id: str) -> str | None:
    with db.exclusive() as conn:
        row = conn.execute(
            "SELECT status FROM tms_beliefs WHERE node_id=?",
            (node_id,),
        ).fetchone()
    return None if row is None else str(row["status"])


def _evidence_state(db: Database, evidence_id: str) -> str:
    with db.exclusive() as conn:
        row = conn.execute(
            "SELECT validation_state FROM evidences WHERE id=?",
            (evidence_id,),
        ).fetchone()
    return str(row["validation_state"])


class TmsWriteAtomicityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.store = ClaimStore(self.db)
        seed_evidence(self.db, "ev_keep", bank="alpha")
        self.claim = _claim(self.store, "我喜欢夜航星", "alpha")
        self.access, _grant = _agent(self.db, ["alpha"])
        self.admin = AccessContext(kind="node", actor_id="node:admin")

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_budget_failure_writes_nothing(self) -> None:
        before_just = _count(self.db, "tms_justifications")
        before_belief = _count(self.db, "tms_beliefs")
        self.store.tms.engine.max_nodes = 0
        pack = self.store.tms.add_and_persist(self.claim, ["ev_keep"], kind="support", actor="t")
        self.assertFalse(pack["ok"])
        self.assertEqual(pack["detail"], "budget_exceeded")
        self.assertEqual(_count(self.db, "tms_justifications"), before_just)
        self.assertEqual(_count(self.db, "tms_beliefs"), before_belief)
        self.assertNotIn(pack["justification"]["justification_id"], self.store.tms.engine._justifications)
        self.assertNotEqual(self.store.tms.engine.belief(self.claim).status, BeliefStatus.IN)

    def test_recompute_exception_restores_memory_and_skips_sql(self) -> None:
        before_just = _count(self.db, "tms_justifications")

        def explode(*_args, **_kwargs):
            raise RuntimeError("recompute failed")

        self.store.tms.engine.propagate = explode
        pack = self.store.tms.add_and_persist(self.claim, ["ev_keep"], kind="support", actor="t")
        self.assertFalse(pack["ok"])
        self.assertEqual(pack["detail"], "recompute_failed")
        self.assertEqual(_count(self.db, "tms_justifications"), before_just)
        self.assertEqual(self.store.tms.engine._by_conclusion.get(self.claim, []), [])

    def test_persist_exception_rolls_back_the_batch(self) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                CREATE TRIGGER tms_beliefs_fail BEFORE INSERT ON tms_beliefs
                BEGIN
                  SELECT RAISE(ROLLBACK, 'persist failed');
                END
                """
            )
        with self.assertRaises(sqlite3.Error):
            self.store.tms.add_and_persist(self.claim, ["ev_keep"], kind="support", actor="t")
        self.assertEqual(_count(self.db, "tms_justifications"), 0)
        self.assertEqual(_count(self.db, "tms_beliefs"), 0)
        self.assertEqual(self.store.tms.engine._by_conclusion.get(self.claim, []), [])

    def test_successful_write_is_one_visible_batch(self) -> None:
        pack = self.store.tms.add_and_persist(self.claim, ["ev_keep"], kind="support", actor="t")
        self.assertTrue(pack["ok"])
        self.assertEqual(self.store.tms.engine.belief(self.claim).status, BeliefStatus.IN)
        self.assertEqual(_belief_status(self.db, self.claim), "in")
        self.assertEqual(_count(self.db, "tms_justifications"), 1)

    def test_invalidate_budget_failure_is_not_ok_and_keeps_revocation(self) -> None:
        first = self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u")
        self.assertTrue(first.get("ok"))
        self.assertEqual(_belief_status(self.db, self.claim), "in")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE evidences SET validation_state='revoked' WHERE id=?",
                ("ev_keep",),
            )
        self.store.tms.engine.max_nodes = 0
        pack = self.store.tms.invalidate_node("ev_keep", reason="revoked", actor="u")
        self.assertFalse(pack["ok"])
        self.assertEqual(pack["detail"], "budget_exceeded")
        self.assertEqual(_evidence_state(self.db, "ev_keep"), "revoked")
        self.assertEqual(_belief_status(self.db, self.claim), "in")
        with self.db.exclusive() as conn:
            row = conn.execute(
                "SELECT valid FROM tms_justifications WHERE conclusion_id=?",
                (self.claim,),
            ).fetchone()
        self.assertEqual(int(row["valid"]), 1)
        for reader in (self.access, self.admin):
            read = self.store.tms.projected_for_access(self.claim, reader)
            self.assertNotEqual(read.status, BeliefStatus.IN)
            self.assertIn("evaluation_incomplete", read.reason_codes)
        source = self.store.tms.projected_for_access("ev_keep", self.access)
        self.assertNotEqual(source.status, BeliefStatus.IN)

    def test_revoked_evidence_withholds_downstream_claims(self) -> None:
        downstream = _claim(self.store, "夜航星会被记住", "alpha")
        self.assertTrue(self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u").get("ok"))
        linked = self.store.tms.add_and_persist(downstream, [self.claim], kind="support", actor="u")
        self.assertTrue(linked["ok"])
        self.assertEqual(_belief_status(self.db, downstream), "in")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE evidences SET validation_state='revoked' WHERE id=?",
                ("ev_keep",),
            )
        self.store.tms.engine.max_nodes = 0
        pack = self.store.tms.invalidate_node("ev_keep", reason="revoked", actor="u")
        self.assertFalse(pack["ok"])
        self.assertEqual(_evidence_state(self.db, "ev_keep"), "revoked")
        self.assertEqual(_belief_status(self.db, downstream), "in")
        for node_id in (self.claim, downstream):
            read = self.store.tms.projected_for_access(node_id, self.access)
            self.assertNotEqual(read.status, BeliefStatus.IN)
            self.assertIn("evaluation_incomplete", read.reason_codes)

    def test_closure_budget_does_not_certify_in(self) -> None:
        self.assertTrue(self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u").get("ok"))
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE evidences SET validation_state='revoked' WHERE id=?",
                ("ev_keep",),
            )
        read = self.store.tms.projected_for_access(self.claim, self.access)
        self.assertNotEqual(read.status, BeliefStatus.IN)
        self.store.tms._support_certification = lambda *_args, **_kwargs: "incomplete"  # type: ignore[method-assign]
        again = self.store.tms._withhold_stale_verified_fact(
            self.claim,
            self.store.tms.engine.belief(self.claim),
        )
        self.assertEqual(again.status, BeliefStatus.UNKNOWN)
        self.assertIn("evaluation_incomplete", again.reason_codes)

    def test_alternate_support_remains_after_one_source_fails_to_recompute(self) -> None:
        seed_evidence(self.db, "ev_other", bank="alpha")
        self.assertTrue(self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u").get("ok"))
        second = self.store.tms.add_and_persist(self.claim, ["ev_other"], kind="support", actor="u")
        self.assertTrue(second["ok"])
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE evidences SET validation_state='revoked' WHERE id=?",
                ("ev_keep",),
            )
        self.store.tms.engine.max_nodes = 0
        pack = self.store.tms.invalidate_node("ev_keep", reason="revoked", actor="u")
        self.assertFalse(pack["ok"])
        self.assertEqual(_evidence_state(self.db, "ev_keep"), "revoked")
        read = self.store.tms.projected_for_access(self.claim, self.access)
        self.assertEqual(read.status, BeliefStatus.IN)

    def test_invalidate_success_still_persists_out(self) -> None:
        self.store.tms.add_and_persist(self.claim, ["ev_keep"], kind="support", actor="t")
        pack = self.store.tms.invalidate_node(self.claim, reason="disputed", actor="u")
        self.assertTrue(pack["ok"])
        self.assertEqual(_belief_status(self.db, self.claim), "out")

    def test_submit_verified_lifecycle_commits_before_tms(self) -> None:
        """submit_verified wraps the claim write and TMS in one mutation.

        A TMS budget failure rolls the claim row back to proposed. The
        in-memory lifecycle must follow that rollback. The read is not IN.
        """
        self.store.tms.engine.max_nodes = 0
        pack = self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u")
        self.assertFalse(pack.get("ok"))
        self.assertEqual(pack.get("detail"), "budget_exceeded")
        claim = self.store.get(self.claim, follow_redirect=False)
        self.assertEqual(claim["lifecycle"], "proposed")
        remembered = self.store._life._status.get(self.claim)
        self.assertNotEqual(getattr(remembered, "value", remembered), "verified")
        self.assertEqual(_count(self.db, "tms_justifications"), 0)
        read = self.store.tms.projected_for_access(self.claim, self.access)
        self.assertNotEqual(read.status, BeliefStatus.IN)

    def test_downstream_alternate_support_stays_in(self) -> None:
        downstream = _claim(self.store, "夜航星会被记住", "alpha")
        seed_evidence(self.db, "ev_other", bank="alpha")
        self.assertTrue(self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u").get("ok"))
        self.assertTrue(self.store.tms.add_and_persist(downstream, [self.claim], kind="support", actor="u")["ok"])
        self.assertTrue(self.store.tms.add_and_persist(downstream, ["ev_other"], kind="support", actor="u")["ok"])
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE evidences SET validation_state='revoked' WHERE id=?",
                ("ev_keep",),
            )
        self.store.tms.engine.max_nodes = 0
        self.assertFalse(self.store.tms.invalidate_node("ev_keep", reason="revoked", actor="u")["ok"])
        read = self.store.tms.projected_for_access(downstream, self.access)
        self.assertEqual(read.status, BeliefStatus.IN)

    def test_submit_verified_persist_exception_restores_memory_lifecycle(self) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                CREATE TRIGGER tms_beliefs_fail BEFORE INSERT ON tms_beliefs
                BEGIN
                  SELECT RAISE(ROLLBACK, 'persist failed');
                END
                """
            )
        with self.assertRaises(sqlite3.Error):
            self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u")
        claim = self.store.get(self.claim, follow_redirect=False)
        self.assertEqual(claim["lifecycle"], "proposed")
        remembered = self.store._life._status.get(self.claim)
        self.assertNotEqual(getattr(remembered, "value", remembered), "verified")
        self.assertEqual(_count(self.db, "tms_justifications"), 0)

    def test_support_closure_withholds_when_budget_is_spent(self) -> None:
        from cognitive_memory.tms.store import _FACT_CLOSURE_BUDGET

        leaf = "n0"
        self.store.tms.engine._belief[leaf] = BeliefStatus.IN
        previous = leaf
        for index in range(1, _FACT_CLOSURE_BUDGET + 1):
            node = f"n{index}"
            self.store.tms.engine.add_justification(node, [previous], kind="support")
            self.store.tms.engine._belief[node] = BeliefStatus.IN
            previous = node
        within = self.store.tms._support_certification(
            f"n{_FACT_CLOSURE_BUDGET - 1}", [_FACT_CLOSURE_BUDGET], set()
        )
        beyond = self.store.tms._support_certification(previous, [_FACT_CLOSURE_BUDGET], set())
        shown = self.store.tms._withhold_stale_verified_fact(
            previous, self.store.tms.engine.belief(previous)
        )
        self.assertEqual(within, "holds")
        self.assertEqual(beyond, "incomplete")
        self.assertEqual(shown.status, BeliefStatus.UNKNOWN)
        self.assertIn("evaluation_incomplete", shown.reason_codes)
        self.assertNotEqual(self.store.tms.engine.belief(previous).status, BeliefStatus.UNKNOWN)
