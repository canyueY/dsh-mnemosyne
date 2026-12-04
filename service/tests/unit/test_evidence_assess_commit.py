# -*- coding: utf-8 -*-
"""Evidence revocation reports commit and TMS completion separately."""

from __future__ import annotations

import sqlite3
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.core.service import MemoryService
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.models import BeliefStatus
from cognitive_memory.tms.store import TmsStore
from tests.support import seed_evidence
from tests.unit.test_tms_propagate_authz import _claim


class _Budget:
    def __enter__(self):
        self._init = TmsStore.__init__

        def init(store, db):
            self._init(store, db)
            store.engine.max_nodes = 0

        TmsStore.__init__ = init  # type: ignore[method-assign]
        return self

    def __exit__(self, *_args):
        TmsStore.__init__ = self._init  # type: ignore[method-assign]


def _state(db: Database, evidence_id: str) -> str | None:
    with db.exclusive() as conn:
        row = conn.execute(
            "SELECT validation_state FROM evidences WHERE id=?",
            (evidence_id,),
        ).fetchone()
    return None if row is None else str(row["validation_state"])


def _belief(db: Database, node_id: str) -> str | None:
    with db.exclusive() as conn:
        row = conn.execute(
            "SELECT status FROM tms_beliefs WHERE node_id=?",
            (node_id,),
        ).fetchone()
    return None if row is None else str(row["status"])


class EvidenceAssessCommitTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.store = ClaimStore(self.db)
        self.evidence = EvidenceObjectStore(self.db)
        seed_evidence(self.db, "ev_keep", bank="alpha")
        self.claim = _claim(self.store, "我喜欢夜航星", "alpha")
        self.admin = AccessContext(kind="node", actor_id="node:admin")
        self.assertTrue(
            self.store.submit_verified(self.claim, evidence_refs=["ev_keep"], actor="u").get("ok")
        )

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _consistent(self, pack: dict, evidence_id: str = "ev_keep") -> None:
        stored = _state(self.db, evidence_id)
        if pack.get("evidence_committed") is True:
            self.assertEqual(stored, "revoked")
            self.assertEqual(pack["evidence"]["validation_state"], "revoked")
        elif pack.get("evidence_committed") is False:
            self.assertNotEqual(stored, "revoked")
        self.assertEqual(pack["evidence_committed"] is True, pack["propagation_completed"] or pack["operation_status"] == "committed_evaluation_pending" or pack["operation_status"] == "committed")
        if pack.get("ok"):
            self.assertTrue(pack["propagation_completed"])
            self.assertTrue(pack["evidence_committed"])

    def test_revoke_and_recompute_both_complete(self) -> None:
        pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        self.assertTrue(pack["ok"])
        self.assertEqual(pack["operation_status"], "committed")
        self.assertEqual(pack["evaluation_status"], "completed")
        self.assertTrue(pack["propagation_completed"])
        self.assertEqual(_belief(self.db, self.claim), "out")
        self._consistent(pack)

    def test_committed_revocation_reports_budget_failure(self) -> None:
        with _Budget():
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        self.assertFalse(pack["ok"])
        self.assertTrue(pack["evidence_committed"])
        self.assertFalse(pack["propagation_completed"])
        self.assertEqual(pack["operation_status"], "committed_evaluation_pending")
        self.assertEqual(pack["evaluation_status"], "incomplete")
        self.assertTrue(pack["revalidation_required"])
        self.assertEqual(_belief(self.db, self.claim), "in")
        read = self.store.tms.projected_for_access(self.claim, self.admin)
        self.assertNotEqual(read.status, BeliefStatus.IN)
        self.assertIn("evaluation_incomplete", read.reason_codes)
        self._consistent(pack)

    def test_rollback_does_not_report_revocation(self) -> None:
        original = self.db.transaction

        @contextmanager
        def fail_after_body():
            with original() as conn:
                yield conn
                raise sqlite3.OperationalError("disk I/O error")

        self.db.transaction = fail_after_body  # type: ignore[method-assign]
        try:
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        finally:
            self.db.transaction = original  # type: ignore[method-assign]
        self.assertFalse(pack["ok"])
        self.assertFalse(pack["evidence_committed"])
        self.assertEqual(pack["operation_status"], "rolled_back")
        self.assertEqual(_state(self.db, "ev_keep"), "valid")
        self._consistent(pack)

    def test_persist_exception_rolls_back_revocation(self) -> None:
        def explode(*_args, **_kwargs):
            raise sqlite3.OperationalError("persist failed")

        original = TmsStore._commit_together
        TmsStore._commit_together = explode  # type: ignore[method-assign]
        try:
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        finally:
            TmsStore._commit_together = original  # type: ignore[method-assign]
        self.assertFalse(pack["ok"])
        self.assertFalse(pack["evidence_committed"])
        self.assertEqual(pack["operation_status"], "rolled_back")
        self.assertEqual(pack["detail"], "rolled_back")
        self.assertEqual(_state(self.db, "ev_keep"), "valid")
        self.assertEqual(_belief(self.db, self.claim), "in")
        self._consistent(pack)

    def test_database_lock_does_not_report_success(self) -> None:
        self.db.connect().execute("PRAGMA busy_timeout=200")
        other = sqlite3.connect(self.db.path, timeout=0.1)
        other.execute("BEGIN IMMEDIATE")
        try:
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        finally:
            other.rollback()
            other.close()
        self.assertFalse(pack["ok"])
        self.assertEqual(pack["detail"], "database_locked")
        self.assertFalse(pack["evidence_committed"])
        self.assertEqual(_state(self.db, "ev_keep"), "valid")
        self._consistent(pack)

    def test_unconfirmed_commit_asks_for_reread(self) -> None:
        original = self.db.transaction
        original_get = self.evidence.get
        confirm = {"on": False}

        @contextmanager
        def fail_after_body():
            with original() as conn:
                yield conn
                confirm["on"] = True
                raise sqlite3.OperationalError("disk I/O error")

        def fail_read(evidence_id: str):
            if confirm["on"]:
                raise sqlite3.OperationalError("confirm read failed")
            return original_get(evidence_id)

        self.db.transaction = fail_after_body  # type: ignore[method-assign]
        self.evidence.get = fail_read  # type: ignore[method-assign]
        try:
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        finally:
            self.db.transaction = original  # type: ignore[method-assign]
            self.evidence.get = original_get  # type: ignore[method-assign]
        self.assertFalse(pack["ok"])
        self.assertIsNone(pack["evidence_committed"])
        self.assertEqual(pack["operation_status"], "commit_unknown")
        self.assertEqual(pack["verify"]["evidence_id"], "ev_keep")
        self.assertEqual(_state(self.db, "ev_keep"), "valid")

    def test_repeat_revoke_stays_revoked(self) -> None:
        first = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        second = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        self.assertTrue(first["ok"])
        self.assertTrue(second["ok"])
        self.assertTrue(second["evidence_committed"])
        self.assertEqual(_state(self.db, "ev_keep"), "revoked")
        self._consistent(second)

    def test_revoke_concurrent_with_verification_matches_database(self) -> None:
        other = _claim(self.store, "夜航星会被记住", "alpha")
        seed_evidence(self.db, "ev_race", bank="alpha")
        packs: list[dict] = []

        def verify() -> None:
            packs.append(self.store.submit_verified(other, evidence_refs=["ev_race"], actor="reviewer"))

        def revoke() -> None:
            packs.append(self.evidence.assess("ev_race", state="revoked", actor="reviewer"))

        threads = [threading.Thread(target=verify), threading.Thread(target=revoke)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        revoke_pack = next(item for item in packs if "evidence_committed" in item)
        self._consistent(revoke_pack, "ev_race")
        if revoke_pack["evidence_committed"]:
            self.assertEqual(_state(self.db, "ev_race"), "revoked")
        else:
            self.assertNotEqual(_state(self.db, "ev_race"), "revoked")

    def test_budget_failure_withholds_downstream_without_new_out(self) -> None:
        downstream = _claim(self.store, "夜航星会被记住", "alpha")
        self.assertTrue(
            self.store.tms.add_and_persist(downstream, [self.claim], kind="support", actor="u")["ok"]
        )
        with _Budget():
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        self.assertTrue(pack["evidence_committed"])
        self.assertFalse(pack["propagation_completed"])
        self.assertEqual(_belief(self.db, downstream), "in")
        for node_id in (self.claim, downstream):
            read = self.store.tms.projected_for_access(node_id, self.admin)
            self.assertNotEqual(read.status, BeliefStatus.IN)
        self._consistent(pack)

    def test_alternate_support_stays_in_when_recompute_is_incomplete(self) -> None:
        seed_evidence(self.db, "ev_other", bank="alpha")
        self.assertTrue(
            self.store.tms.add_and_persist(self.claim, ["ev_other"], kind="support", actor="u")["ok"]
        )
        with _Budget():
            pack = self.evidence.assess("ev_keep", state="revoked", actor="reviewer")
        self.assertTrue(pack["evidence_committed"])
        self.assertFalse(pack["ok"])
        read = self.store.tms.projected_for_access(self.claim, self.admin)
        self.assertEqual(read.status, BeliefStatus.IN)
        self.assertEqual(_state(self.db, "ev_other"), "valid")
        self._consistent(pack)

    def test_api_body_matches_database(self) -> None:
        app = create_app(MemoryService(self.db), access_token="node-token")
        from cognitive_memory.identity.grants import register_agent, issue_grant
        register_agent(self.db, agent_id="api-assessment-operator")
        grant = issue_grant(self.db,"api-assessment-operator",permissions=["memory.write"],banks=["alpha"])
        headers={"Authorization":"Bearer node-token","X-Permit-Agent-Id":"api-assessment-operator",
                 "X-Permit-Grant-Id":grant["grant"]["id"],"X-Permit-Agent-Token":grant["agent_token"]}
        client=TestClient(app)
        issued=client.post("/api/v1/write-permits",headers=headers,json={
            "operation":"evidence.assess","target_id":"ev_keep","payload":{"state":"revoked"},
        })
        self.assertEqual(issued.status_code,200,issued.text)
        token=issued.json()
        headers.update({"X-Write-Permit-Id":token["permit_id"],"X-Write-Permit-Token":token["permit_token"]})
        with _Budget():
            response = client.post("/api/v1/evidences/ev_keep/assessment",headers=headers,json={"state":"revoked"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertFalse(body["ok"])
        self.assertTrue(body["evidence_committed"])
        self.assertFalse(body["propagation_completed"])
        self.assertEqual(_state(self.db, "ev_keep"), "revoked")
        self.assertEqual(body["evidence"]["validation_state"], "revoked")
