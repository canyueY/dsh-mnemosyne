# -*- coding: utf-8 -*-
"""P1.0: propagate authorization, revocation fence, late commit, concurrency.

The invisible-premise projection expectation was corrected in P1.2.
Unavailable evidence is not a refutation. See test_tms_read_projection.py.
"""

from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.judgment.truth_value import TruthValue
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.authorize import TmsAuthzError
from cognitive_memory.tms.models import BeliefStatus
from tests.support import seed_evidence


def _claim(store: ClaimStore, text: str, bank: str) -> str:
    created = store.propose_from_text(text, bank_id=bank)
    if created.get("same_as"):
        return created["same_as"]
    return created["claim_id"]


def _agent(db: Database, banks: list[str]) -> tuple[AccessContext, dict]:
    with db.transaction() as conn:
        for bank in banks:
            conn.execute(
                """
                INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at)
                VALUES (?, ?, '', '{}', 't', 't')
                ON CONFLICT(id) DO NOTHING
                """,
                (bank, bank),
            )
    registered = register_agent(db)
    agent_id = registered["principal"]["id"]
    issued = issue_grant(
        db,
        agent_id,
        permissions=["memory.read", "memory.write"],
        banks=banks,
        expires_in_sec=3600,
    )
    grant = issued["grant"]
    access = AccessContext(
        kind="agent",
        actor_id=agent_id,
        banks=list(banks),
        permissions=["memory.read", "memory.write"],
        grant_id=grant["id"],
    )
    return access, grant


class ProjectionLockTests(unittest.TestCase):
    def test_invisible_premise_currently_projects_out(self) -> None:
        """Same fixture as the P1.0 characterization of the projection bug.

        Old expectation, locked before the fix: status OUT and reason
        ``projected_visible_premises``. The read path dropped any AND
        justification that contained a premise outside the caller's banks,
        then treated "no remaining support" as the claim being false.

        That expectation was wrong. ADR-CBCC-001: evidence the caller cannot
        see is unavailable, not a proof that the claim does not hold. Callers
        that treated this OUT as a refutation were reading a visibility
        failure. The stored engine belief is unchanged: both premises are
        true, so propagate still marks the claim IN. Only the principal-scoped
        read changes, to UNKNOWN with ``premise_unavailable``.
        """
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(tmp.name) / "memory.db")
        try:
            store = ClaimStore(db)
            seed_evidence(db, "ev_visible", bank="alpha")
            seed_evidence(db, "ev_hidden", bank="beta")
            claim_id = _claim(store, "我喜欢夜航星", "alpha")
            engine = store.tms.engine
            engine.set_premise_truth("ev_visible", TruthValue.TRUE)
            engine.set_premise_truth("ev_hidden", TruthValue.TRUE)
            engine.add_justification(claim_id, ["ev_visible", "ev_hidden"], kind="support")
            engine.propagate([claim_id, "ev_visible", "ev_hidden"])
            self.assertEqual(engine.belief(claim_id).status, BeliefStatus.IN)
            access, _grant = _agent(db, ["alpha"])
            projected = store.tms.projected_for_access(claim_id, access)
            self.assertEqual(projected.status, BeliefStatus.UNKNOWN)
            self.assertIn("premise_unavailable", projected.reason_codes)
            self.assertNotIn("projected_visible_premises", projected.reason_codes)
            self.assertNotIn("ev_hidden", projected.reason_codes)
            self.assertEqual(projected.supporting_justification_ids, [])
        finally:
            db.close()
            tmp.cleanup()


class PropagateAuthzTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.store = ClaimStore(self.db)
        seed_evidence(self.db, "ev_alpha", bank="alpha")
        seed_evidence(self.db, "ev_beta", bank="beta")
        self.alpha = _claim(self.store, "我喜欢夜航星", "alpha")
        self.beta = _claim(self.store, "我喜欢晨雾", "beta")
        self.store.submit_verified(self.alpha, evidence_refs=["ev_alpha"], actor="setup")
        self.access, self.grant = _agent(self.db, ["alpha"])
        self.admin = AccessContext(kind="node", actor_id="node:admin")

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _belief_row(self, node_id: str) -> str | None:
        with self.db.exclusive() as conn:
            row = conn.execute(
                "SELECT status FROM tms_beliefs WHERE node_id=?",
                (node_id,),
            ).fetchone()
        return None if row is None else str(row["status"])

    def test_other_bank_seed_is_rejected(self) -> None:
        before = dict(self.store.tms.engine._belief)
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.access,
                [self.beta],
                home_bank_id="alpha",
            )
        self.assertEqual(caught.exception.code, "bank_forbidden")
        self.assertEqual(self.store.tms.engine._belief, before)

    def test_home_bank_required(self) -> None:
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.admin,
                [self.alpha],
                home_bank_id="",
            )
        self.assertEqual(caught.exception.code, "bank_required")

    def test_admin_seed_must_belong_to_named_bank(self) -> None:
        before = self._belief_row(self.beta)
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.admin,
                [self.beta],
                home_bank_id="alpha",
            )
        self.assertEqual(caught.exception.code, "bank_forbidden")
        self.assertEqual(self._belief_row(self.beta), before)

    def test_unknown_node_is_not_propagated(self) -> None:
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.admin,
                ["not-a-stored-object"],
                home_bank_id="alpha",
            )
        self.assertEqual(caught.exception.code, "node_unknown")

    def test_authorized_propagate_keeps_supported_belief(self) -> None:
        result = self.store.tms.propagate_for_access(
            self.access,
            [self.alpha],
            home_bank_id="alpha",
            authz_revision=str(self.grant["revision"]),
        )
        self.assertTrue(result["ok"])
        self.assertEqual(result["authz_revision"], str(self.grant["revision"]))
        self.assertEqual(self.store.tms.engine.belief(self.alpha).status, BeliefStatus.IN)

    def test_revoked_grant_cannot_propagate_or_read_in(self) -> None:
        before = self._belief_row(self.alpha)
        revoke_grant(self.db, self.access.actor_id, reason="p1.0")
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.access,
                [self.alpha],
                home_bank_id="alpha",
                authz_revision=self.grant["updated_at"],
            )
        self.assertEqual(caught.exception.code, "authz_revoked")
        self.assertEqual(self._belief_row(self.alpha), before)
        read = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["authz_revoked"])

    def test_stale_revision_is_rejected(self) -> None:
        stale = str(self.grant["revision"])
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE agent_grants SET revision=revision+1 WHERE id=?",
                (self.grant["id"],),
            )
        before = dict(self.store.tms.engine._belief)
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.access,
                [self.alpha],
                home_bank_id="alpha",
                authz_revision=stale,
            )
        self.assertEqual(caught.exception.code, "authz_stale")
        self.assertEqual(self.store.tms.engine._belief, before)

    def test_revoke_at_commit_restores_beliefs(self) -> None:
        """The commit fence must fail closed if the grant is revoked after propagation starts."""
        from dataclasses import replace

        from cognitive_memory.identity import grants as grants_mod

        before = dict(self.store.tms.engine._belief)
        original = grants_mod.get_grant_by_id
        calls = {"n": 0}

        def wrapped(db, grant_id):
            grant = original(db, grant_id)
            calls["n"] += 1
            if calls["n"] >= 2 and grant is not None and grant.id == self.grant["id"]:
                return replace(grant, revoked_at="2026-11-12T00:00:00Z", token_hash="")
            return grant

        grants_mod.get_grant_by_id = wrapped
        try:
            with self.assertRaises(TmsAuthzError) as caught:
                self.store.tms.propagate_for_access(
                    self.access,
                    [self.alpha],
                    home_bank_id="alpha",
                )
            self.assertEqual(caught.exception.code, "authz_revoked")
        finally:
            grants_mod.get_grant_by_id = original
        self.assertGreaterEqual(calls["n"], 2)
        self.assertEqual(self.store.tms.engine._belief, before)

    def test_budget_exhausted_does_not_persist_or_keep_partial_belief(self) -> None:
        before = self._belief_row(self.alpha)
        prior = dict(self.store.tms.engine._belief)
        with self.assertRaises(TmsAuthzError) as caught:
            self.store.tms.propagate_for_access(
                self.access,
                [self.alpha],
                home_bank_id="alpha",
                max_nodes=0,
            )
        self.assertEqual(caught.exception.code, "budget_exceeded")
        self.assertEqual(self._belief_row(self.alpha), before)
        self.assertEqual(self.store.tms.engine._belief, prior)

    def test_missing_premise_is_not_forced_true(self) -> None:
        lone = _claim(self.store, "桌上有一杯水", "alpha")
        pack = self.store.tms.add_and_persist(lone, ["missing-premise"], kind="support", actor="t")
        self.assertIsNone(self.store.tms.engine._premise_truth.get("missing-premise"))
        self.assertNotEqual(pack["belief"]["status"], BeliefStatus.IN.value)

    def test_concurrent_propagate_and_revoke(self) -> None:
        start = threading.Barrier(2)
        outcome: dict[str, str] = {}

        def propagate() -> None:
            start.wait()
            try:
                self.store.tms.propagate_for_access(
                    self.access,
                    [self.alpha],
                    home_bank_id="alpha",
                )
                outcome["propagate"] = "ok"
            except TmsAuthzError as exc:
                outcome["propagate"] = exc.code

        def revoke() -> None:
            start.wait()
            revoke_grant(self.db, self.access.actor_id, reason="concurrent")
            outcome["revoke"] = "ok"

        threads = [threading.Thread(target=propagate), threading.Thread(target=revoke)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertIn(outcome.get("propagate"), {"ok", "authz_revoked"})
        read = self.store.tms.projected_for_access(self.alpha, self.access)
        self.assertEqual(read.status, BeliefStatus.UNKNOWN)
        self.assertEqual(read.reason_codes, ["authz_revoked"])

    def test_concurrent_writes_do_not_crash(self) -> None:
        start = threading.Barrier(2)
        errors: list[BaseException] = []

        def once() -> None:
            start.wait()
            try:
                self.store.tms.propagate_for_access(
                    self.admin,
                    [self.alpha],
                    home_bank_id="alpha",
                )
            except BaseException as exc:  # noqa: BLE001 — fail the test with the real error
                errors.append(exc)

        threads = [threading.Thread(target=once), threading.Thread(target=once)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertIn(
            self.store.tms.engine.belief(self.alpha).status,
            {BeliefStatus.IN, BeliefStatus.OUT, BeliefStatus.UNKNOWN},
        )


if __name__ == "__main__":
    unittest.main()
