# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import (
    FederationError,
    evaluate_claim,
    get_dependency,
    impact_preview,
    process_bank,
    process_banks,
    publish_source,
    record_interrupted,
    register_dependency,
    resume_evaluations,
)
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant


class CrossBankDependencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b", "bank-c", "bank-d"):
                conn.execute(
                    """
                    INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at)
                    VALUES (?, ?, '', '{}', ?, ?)
                    """,
                    (bank, bank, now, now),
                )
        register_agent(self.db, agent_id="agent:fed", display_name="fed")
        register_agent(self.db, agent_id="agent:outsider", display_name="out")
        self.token = issue_grant(
            self.db,
            "agent:fed",
            permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c", "bank-d"],
            expires_in_sec=600,
        )["agent_token"]
        self.outsider = issue_grant(
            self.db,
            "agent:outsider",
            permissions=["memory.read"],
            banks=["personal"],
            expires_in_sec=600,
        )["agent_token"]
        self._evidence("evd-a", "bank-a")
        self._claim("clm-a", "bank-a")
        self._claim("clm-b", "bank-b")
        self._claim("clm-c", "bank-c")
        self._claim("clm-d", "bank-d")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=1, lifecycle="active", belief="available",
        )

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _evidence(self, eid: str, bank: str) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES (?, ?, 'synthetic', '', ?, 'partial', '', '', 'test', 'support',
                         'unverified', '{}', '[]', '{}', ?, ?)
                """,
                (eid, bank, "fp-" + eid, now, now),
            )

    def _claim(self, cid: str, bank: str) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                """,
                (cid, bank, "hash-" + cid, now, now),
            )

    def _depend(self, consumer_bank: str, consumer: str, source_bank: str, source: str, source_type: str, group: str, key: str, **meta):
        return register_dependency(
            self.db,
            agent_id="agent:fed",
            consumer_bank_id=consumer_bank,
            consumer_instance_id=consumer,
            source_bank_id=source_bank,
            source_object_ref=source,
            source_object_type=source_type,
            dependency_group_id=group,
            idempotency_key=key,
            metadata=meta or None,
        )

    def _belief(self, node: str) -> str | None:
        row = self.db.connect().execute(
            "SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?",
            (node,),
        ).fetchone()
        if row is None:
            return None
        return {"in": "IN", "out": "OUT", "unknown": "UNKNOWN"}.get(str(row["status"]), str(row["status"]))

    def _chain(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        process_bank(self.db, "bank-a")
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "g1", "dep-b")
        process_bank(self.db, "bank-b")
        self._depend("bank-c", "clm-c", "bank-b", "clm-b", "claim", "g1", "dep-c")
        process_bank(self.db, "bank-c")

    def test_e1_normal_propagation(self) -> None:
        started = time.perf_counter()
        self._chain()
        self.assertEqual(self._belief("clm-a"), "IN")
        self.assertEqual(self._belief("clm-b"), "IN")
        self.assertEqual(self._belief("clm-c"), "IN")
        self.assertLess(time.perf_counter() - started, 5)

    def test_e2_source_revoke_does_not_write_foreign_belief(self) -> None:
        self._chain()
        before = self._belief("evd-a")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="unknown",
        )
        process_banks(self.db, ["bank-a", "bank-b", "bank-c"])
        self.assertIsNone(before)
        self.assertIsNone(self._belief("evd-a"))
        self.assertEqual(self._belief("clm-b"), "UNKNOWN")
        self.assertEqual(self._belief("clm-c"), "UNKNOWN")
        home = self.db.connect().execute(
            "SELECT home_bank_id FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["home_bank_id"]
        self.assertEqual(home, "bank-b")

    def test_e3_alternate_or_support_keeps_claim(self) -> None:
        self._evidence("evd-alt", "bank-b")
        publish_source(
            self.db, source_bank_id="bank-b", source_object_ref="evd-alt",
            source_object_type="evidence", revision=1, lifecycle="active", belief="available",
        )
        self._chain()
        self._depend("bank-b", "clm-b", "bank-b", "evd-alt", "evidence", "g2", "dep-alt")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="unknown",
        )
        process_banks(self.db, ["bank-a", "bank-b"])
        self.assertEqual(self._belief("clm-b"), "IN")

    def test_e4_grant_loss_is_not_out(self) -> None:
        self._chain()
        revoke_grant(self.db, "agent:fed", reason="e4")
        result = evaluate_claim(
            self.db, "clm-b", home_bank_id="bank-b", reason="grant",
            expected_revision=None, idempotency_key="e4",
        )
        self.assertEqual(result["current_belief"], "UNKNOWN")
        self.assertNotEqual(result["current_belief"], "OUT")
        status = self.db.connect().execute(
            "SELECT dependency_status FROM cross_bank_dependency WHERE consumer_instance_id='clm-b'"
        ).fetchone()["dependency_status"]
        self.assertEqual(status, "ACCESS_UNAVAILABLE")

    def test_e5_duplicate_event_is_idempotent(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        process_bank(self.db, "bank-a")
        process_bank(self.db, "bank-a")
        count = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE claim_instance_id='clm-a'"
        ).fetchone()["n"]
        self.assertEqual(count, 1)

    def test_e6_older_event_does_not_rewind(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="unknown",
        )
        process_bank(self.db, "bank-a")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=1, lifecycle="active", belief="available",
        )
        process_bank(self.db, "bank-a")
        row = self.db.connect().execute(
            "SELECT source_revision, dependency_status FROM cross_bank_dependency WHERE consumer_instance_id='clm-a'"
        ).fetchone()
        self.assertEqual(int(row["source_revision"]), 2)
        self.assertEqual(row["dependency_status"], "SOURCE_REVOKED")

    def test_e7_budget_does_not_commit_belief(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        evaluate_claim(
            self.db, "clm-a", home_bank_id="bank-a", reason="seed",
            expected_revision=None, idempotency_key="e7-seed",
        )
        self.assertEqual(self._belief("clm-a"), "IN")
        result = evaluate_claim(
            self.db, "clm-a", home_bank_id="bank-a", reason="budget",
            expected_revision=None, idempotency_key="e7-budget", budget_leaves=0,
        )
        self.assertEqual(result["evaluation_status"], "BUDGET_EXCEEDED")
        self.assertTrue(result["retry_available"])
        self.assertEqual(self._belief("clm-a"), "IN")
        stored = self.db.connect().execute(
            "SELECT computed_belief FROM claim_evaluation_record WHERE evaluation_id=?",
            (result["evaluation_id"],),
        ).fetchone()["computed_belief"]
        self.assertIsNone(stored)

    def test_e8_one_consumer_failure_does_not_block_another(self) -> None:
        self._depend("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "g1", "dep-b")
        self._depend("bank-d", "clm-d", "bank-a", "evd-a", "evidence", "g1", "dep-d", inject_failure=True)
        out = process_banks(self.db, ["bank-b", "bank-d"])
        self.assertEqual(self._belief("clm-b"), "IN")
        self.assertIsNone(self._belief("clm-d"))
        self.assertEqual(out["bank-d"]["evaluations"][0]["evaluation_status"], "FAILED")
        self.assertNotEqual(self._belief("clm-b"), "OUT")

    def test_e9_resume_after_interruption(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        evaluation_id = record_interrupted(self.db, consumer_bank_id="bank-a", claim_instance_id="clm-a")
        resumed = resume_evaluations(self.db, "bank-a")
        self.assertIn(evaluation_id, resumed["resumed"])
        status = self.db.connect().execute(
            "SELECT evaluation_status, computed_belief FROM claim_evaluation_record WHERE evaluation_id=?",
            (evaluation_id,),
        ).fetchone()
        self.assertEqual(status["evaluation_status"], "COMPLETED")
        self.assertEqual(status["computed_belief"], "IN")
        self.assertEqual(self._belief("clm-a"), "IN")

    def test_e10_unauthorized_bank_sees_nothing(self) -> None:
        created = self._depend("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "g1", "dep-b")
        with self.assertRaises(FederationError) as caught:
            get_dependency(self.db, created["dependency_id"], agent_id="agent:outsider")
        self.assertEqual(caught.exception.code, "not_found")
        with self.assertRaises(FederationError) as preview:
            impact_preview(self.db, agent_id="agent:outsider", source_bank_id="bank-a", source_object_ref="evd-a")
        self.assertEqual(preview.exception.code, "not_found")
        payload = self.db.connect().execute("SELECT payload_json FROM events").fetchall()
        for row in payload:
            self.assertNotIn("secret-body", row["payload_json"])
            self.assertNotIn("content", row["payload_json"])

    def test_unresolved_knowledge_and_api(self) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO tms_beliefs(node_id, status, reason_codes_json, updated_at, home_bank_id, belief_instance_id)
                VALUES ('knw-unknown', 'UNKNOWN', '[]', ?, NULL, NULL)
                """,
                (now,),
            )
        with self.assertRaises(FederationError) as caught:
            self._depend("bank-a", "clm-a", "bank-a", "knw-unknown", "knowledge", "g1", "dep-k")
        self.assertEqual(caught.exception.code, "ownership_unresolved")
        client = TestClient(self.ctx.app)
        headers = {"X-Agent-Id": "agent:fed", "X-Agent-Token": self.token}
        created = client.post("/cbcc/dependencies", headers=headers, json={
            "consumer_bank_id": "bank-a",
            "consumer_instance_id": "clm-a",
            "source_bank_id": "bank-a",
            "source_object_ref": "evd-a",
            "source_object_type": "evidence",
            "dependency_group_id": "g1",
            "idempotency_key": "api-1",
        })
        self.assertEqual(created.status_code, 200)
        dependency_id = created.json()["dependency_id"]
        again = client.post("/cbcc/dependencies", headers=headers, json={
            "consumer_bank_id": "bank-a",
            "consumer_instance_id": "clm-a",
            "source_bank_id": "bank-a",
            "source_object_ref": "evd-a",
            "source_object_type": "evidence",
            "dependency_group_id": "g1",
            "idempotency_key": "api-1",
        })
        self.assertEqual(again.json()["dependency_id"], dependency_id)
        denied = client.get(f"/cbcc/dependencies/{dependency_id}", headers={
            "X-Agent-Id": "agent:outsider", "X-Agent-Token": self.outsider,
        })
        self.assertEqual(denied.status_code, 404)
        evaluated = client.post("/cbcc/claims/clm-a/evaluate", headers=headers, json={
            "home_bank_id": "bank-a",
            "idempotency_key": "api-eval",
            "evaluation_reason": "api",
            "expected_revision": 1,
        })
        self.assertEqual(evaluated.status_code, 200)
        body = evaluated.json()
        self.assertEqual(body["current_belief"], "IN")
        fetched = client.get(f"/cbcc/evaluations/{body['evaluation_id']}", headers=headers)
        self.assertEqual(fetched.status_code, 200)
        preview = client.get("/cbcc/impact/preview", headers=headers, params={
            "source_bank_id": "bank-a", "source_object_ref": "evd-a",
        })
        self.assertEqual(preview.status_code, 200)
        self.assertIn("affected_consumers", preview.json())
        self.assertNotIn("source_object_ref", preview.json())

    def test_production_path_is_refused(self) -> None:
        class _Db:
            path = r"C:\Users\x\AppData\Local\Mnemosyne Memory Bank\data\memory.db"

        with self.assertRaises(FederationError) as caught:
            publish_source(
                _Db(), source_bank_id="bank-a", source_object_ref="evd-a",
                source_object_type="evidence", revision=1, lifecycle="active",
            )
        self.assertEqual(caught.exception.code, "production_forbidden")

    def test_premises_use_dependency_ids(self) -> None:
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "dep-a")
        evaluate_claim(
            self.db, "clm-a", home_bank_id="bank-a", reason="leaf",
            expected_revision=None, idempotency_key="leaf",
        )
        raw = self.db.connect().execute(
            "SELECT premises_json FROM tms_justifications WHERE conclusion_id='clm-a'"
        ).fetchone()["premises_json"]
        premises = json.loads(raw)
        self.assertTrue(premises)
        self.assertNotIn("evd-a", premises)
        self.assertTrue(all(item.startswith("dep_") for item in premises))
