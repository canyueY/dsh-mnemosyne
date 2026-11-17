# -*- coding: utf-8 -*-
"""Review supplement: one more counted failure after an authorized release.

This records the counter that is already in _record_failure.
It does not add a retry epoch or change the inbox by hand.
"""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY") or key == "M2A81_CRASH":
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_consistency import authorize_reprocess, project, propagate
from cognitive_memory.cbcc_federation import get_evaluation, process_bank, publish_source, read_claim_state, register_dependency
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import LOCAL_VERIFIED


class ReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b"):
                conn.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?, ?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES ('evd-1', 'bank-a', 'synthetic', '', 'fp', 'partial', 'ind', '', 'test', 'support',
                         'unverified', '{}', '[]', ?, ?, ?)
                """,
                (json.dumps({"summary": "synthetic-body-evd-1"}), now, now),
            )
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES ('clm-1', 'bank-b', 'v1', '{}', '', 'h', 'proposed', 'unverified', '{}', ?, ?)
                """,
                (now, now),
            )
        register_agent(self.db, agent_id="agent:link", display_name="link")
        issue_grant(self.db, "agent:link", permissions=["memory.read", "memory.write"], banks=["bank-a", "bank-b"], expires_in_sec=3600)
        register_agent(self.db, agent_id="agent:ops", display_name="ops")
        issue_grant(self.db, "agent:ops", permissions=["memory.read", "memory.write"], banks=["bank-b"], expires_in_sec=3600)
        self.host = SingleHost(Path(self.tmp.name) / "trust")
        self.host.initialize()

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _inject(self, enabled: bool) -> None:
        with self.db.transaction() as conn:
            row = conn.execute("SELECT metadata_json FROM cross_bank_dependency WHERE consumer_instance_id='clm-1'").fetchone()
            meta = json.loads(row["metadata_json"])
            if enabled:
                meta["inject_failure"] = "1"
            else:
                meta.pop("inject_failure", None)
            conn.execute(
                "UPDATE cross_bank_dependency SET metadata_json=? WHERE consumer_instance_id='clm-1'",
                (json.dumps(meta),),
            )

    def _records(self) -> list[tuple[str, int]]:
        rows = self.db.connect().execute(
            """
            SELECT evaluation_status, retry_count FROM claim_evaluation_record
            WHERE claim_instance_id='clm-1' AND failure_reason='injected_failure'
            ORDER BY created_at, evaluation_id
            """
        ).fetchall()
        return [(str(row["evaluation_status"]), int(row["retry_count"])) for row in rows]

    def test_release_then_another_failure_blocks_again_without_resetting_history(self) -> None:
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id="bank-b", consumer_instance_id="clm-1",
            source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="rev-dep",
        )
        KnowledgeStore(self.db).from_claims(["clm-1"], name="k-review")
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        self.assertEqual(self._status(), "in")
        revoked = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._inject(True)
        seen = [process_bank(self.db, "bank-b")["evaluations"][0]["evaluation_status"] for _ in range(3)]
        self.assertEqual(seen, ["FAILED", "FAILED", "BLOCKED"])
        self.assertEqual(self._records(), [("FAILED", 1), ("FAILED", 2), ("BLOCKED", 3)])
        first_gate = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertFalse(first_gate["verified"])
        self.assertIsNone(first_gate["current_belief"])
        self.assertEqual(first_gate["propagation_status"], "human_required")
        kept = self._count()
        process_bank(self.db, "bank-b")
        self.assertEqual(self._count(), kept)
        inbox = self.db.connect().execute(
            "SELECT result, processed_at FROM federation_inbox WHERE event_id=? AND consumer_bank_id='bank-b'",
            (revoked["event_id"],),
        ).fetchone()
        self.assertEqual(str(inbox["result"]), "BLOCKED")
        before = self._status()
        released = authorize_reprocess(
            self.db, operator_id="agent:ops", consumer_bank_id="bank-b", event_id=revoked["event_id"],
            reason="review another attempt", expected_processed_at=str(inbox["processed_at"]),
            expected_source_revision=2, client=self.host.client, policy=LOCAL_VERIFIED,
        )
        self.assertEqual(released["previous_result"], "BLOCKED")
        self.assertEqual(released["result"], "RETRY_REQUIRED")
        self.assertEqual(self._status(), before)
        audits = self.db.connect().execute(
            "SELECT decision, detail_json FROM agent_audit WHERE action='cbcc.reprocess' AND decision='allow'"
        ).fetchall()
        self.assertEqual(len(audits), 1)
        self.assertIn(revoked["event_id"], str(audits[0]["detail_json"]))
        again = process_bank(self.db, "bank-b")
        self.assertEqual(again["evaluations"][0]["evaluation_status"], "BLOCKED")
        self.assertEqual(
            self._records(),
            [("FAILED", 1), ("FAILED", 2), ("BLOCKED", 3), ("BLOCKED", 3)],
        )
        failed_rows = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE claim_instance_id='clm-1' AND evaluation_status='FAILED'"
        ).fetchone()
        self.assertEqual(int(failed_rows["n"]), 2)
        self.assertEqual(str(self._inbox(revoked["event_id"])["result"]), "BLOCKED")
        after = self._count()
        process_bank(self.db, "bank-b")
        self.assertEqual(self._count(), after)
        gate = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertFalse(gate["verified"])
        self.assertNotEqual(gate["current_belief"], "in")
        self.assertEqual(gate["propagation_status"], "human_required")
        viewed = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
        self.assertNotEqual(viewed.get("belief"), "in")
        self.assertIsNone(viewed.get("body"))
        self.assertNotIn("synthetic-body-evd-1", json.dumps(viewed))
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        knowledge = KnowledgeStore(self.db).list()[0]
        self.assertEqual(knowledge["status"], "proposed")
        self.assertNotIn(knowledge["status"], {"validated", "active"})
        historical = self.db.connect().execute(
            """
            SELECT evaluation_id, computed_belief FROM claim_evaluation_record
            WHERE claim_instance_id='clm-1' AND evaluation_status='COMPLETED'
            ORDER BY created_at LIMIT 1
            """
        ).fetchone()
        old = get_evaluation(self.db, str(historical["evaluation_id"]), agent_id="agent:link")
        self.assertEqual(old["current_belief"], "IN")
        self.assertEqual(str(historical["computed_belief"]), "IN")
        self.assertEqual(len(self._records()), 4)
        self.assertEqual(len(self.db.connect().execute(
            "SELECT id FROM agent_audit WHERE action='cbcc.reprocess' AND decision='allow'"
        ).fetchall()), 1)

    def _status(self) -> str | None:
        row = self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id='clm-1'").fetchone()
        return None if row is None else str(row["status"])

    def _count(self) -> int:
        row = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE claim_instance_id='clm-1'"
        ).fetchone()
        return int(row["n"])

    def _inbox(self, event_id: str):
        return self.db.connect().execute(
            "SELECT result FROM federation_inbox WHERE event_id=? AND consumer_bank_id='bank-b'",
            (event_id,),
        ).fetchone()


if __name__ == "__main__":
    unittest.main()
