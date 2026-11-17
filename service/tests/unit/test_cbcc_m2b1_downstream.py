# -*- coding: utf-8 -*-
"""Isolated downstream slice: the claim gate decides current knowledge trust."""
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
from cognitive_memory.cbcc_consistency import authorize_reprocess, propagate
from cognitive_memory.cbcc_downstream import agent_fragment, claim_selectable, project_knowledge, record_sync
from cognitive_memory.cbcc_federation import get_evaluation, process_bank, publish_source, read_claim_state, register_dependency
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import LOCAL_VERIFIED
from tests.support import seed_evidence


class DownstreamTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b", "bank-c"):
                conn.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?, ?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
        register_agent(self.db, agent_id="agent:link", display_name="link")
        issue_grant(self.db, "agent:link", permissions=["memory.read", "memory.write"], banks=["bank-a", "bank-b", "bank-c"], expires_in_sec=3600)
        register_agent(self.db, agent_id="agent:ops", display_name="ops")
        issue_grant(self.db, "agent:ops", permissions=["memory.read", "memory.write"], banks=["bank-b"], expires_in_sec=3600)
        register_agent(self.db, agent_id="agent:narrow", display_name="narrow")
        issue_grant(self.db, "agent:narrow", permissions=["memory.read"], banks=["bank-c"], expires_in_sec=3600)
        self.host = SingleHost(Path(self.tmp.name) / "trust")
        self.host.initialize()

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _evidence(self, eid: str) -> None:
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES (?, 'bank-a', 'synthetic', '', ?, 'partial', ?, '', 'test', 'support',
                         'unverified', '{}', '[]', ?, ?, ?)
                """,
                (eid, "fp-" + eid, "ind-" + eid, json.dumps({"summary": "synthetic-body-" + eid}), now, now),
            )

    def _claim(self, cid: str, bank: str) -> None:
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                """,
                (cid, bank, "h-" + cid, now, now),
            )

    def _depend(self, consumer_bank: str, consumer: str, source: str, group: str, key: str) -> None:
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id=consumer_bank, consumer_instance_id=consumer,
            source_bank_id="bank-a", source_object_ref=source, source_object_type="evidence",
            dependency_group_id=group, idempotency_key=key,
        )

    def _support(self, eid: str, cid: str, bank: str, key: str) -> None:
        self._evidence(eid)
        self._claim(cid, bank)
        publish_source(self.db, source_bank_id="bank-a", source_object_ref=eid, source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend(bank, cid, eid, "g-" + cid, key)
        propagate(self.db, [bank], client=self.host.client, policy=LOCAL_VERIFIED)
        local_ref = seed_evidence(self.db, "local-" + cid, bank=bank)
        verified = ClaimStore(self.db).submit_verified(cid, evidence_refs=[local_ref], actor="fixture-reviewer")
        self.assertTrue(verified["ok"], verified)

    def _knowledge(self, claims: list[str], *, aggregation: str | None, description: str = "public-summary") -> str:
        created = KnowledgeStore(self.db).from_claims(claims, name="k", description=description)
        knowledge_id = created["knowledge"]["id"]
        if aggregation is not None:
            with self.db.transaction() as conn:
                conn.execute(
                    "UPDATE knowledge_nodes SET validation_json=? WHERE id=?",
                    (json.dumps({"aggregation": aggregation}, sort_keys=True), knowledge_id),
                )
        return knowledge_id

    def _same_shape(self, left: dict, right: dict) -> None:
        self.assertEqual(left["visible"], right["visible"])
        self.assertEqual(left["verified"], right["verified"])
        self.assertEqual(left["belief"], right["belief"])
        self.assertEqual(left["body"], right["body"])
        self.assertEqual(left["text"], right["text"])

    def test_current_gate_not_stored_status_decides_the_projection(self) -> None:
        self._support("evd-1", "clm-1", "bank-b", "dep-1")
        knowledge_id = self._knowledge(["clm-1"], aggregation=None)
        record_sync(self.db, knowledge_id)
        view = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        fragment = agent_fragment(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertTrue(view["verified"])
        self.assertEqual(view["belief"], "in")
        self.assertEqual(view["sync_status"], "CURRENT")
        self.assertEqual(view["cognitive_status"], "validated")
        self.assertEqual(view["text"], "public-summary")
        self.assertIsNone(view["body"])
        self.assertEqual(fragment["verified"], view["verified"])
        self.assertEqual(fragment["belief"], view["belief"])
        self.assertEqual(fragment["sync_status"], view["sync_status"])
        self.assertEqual(fragment["text"], view["text"])
        self.assertNotEqual(KnowledgeStore(self.db).get(knowledge_id)["status"], "active")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        stale = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertFalse(stale["verified"])
        self.assertIsNone(stale["belief"])
        self.assertNotEqual(stale["belief"], False)
        self.assertEqual(stale["sync_status"], "STALE")
        self.assertIsNone(stale["text"])
        stored = KnowledgeStore(self.db).get(knowledge_id)
        self.assertEqual(stored["validation"]["sync_status"], "CURRENT")
        self.assertEqual(stored["status"], "validated")
        record_sync(self.db, knowledge_id)
        followed = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertFalse(followed["verified"])
        self.assertEqual(KnowledgeStore(self.db).get(knowledge_id)["status"], "proposed")
        again = record_sync(self.db, knowledge_id)
        self.assertFalse(again["changed"])
        version = self.db.connect().execute("SELECT version FROM knowledge_nodes WHERE id=?", (knowledge_id,)).fetchone()
        record_sync(self.db, knowledge_id)
        version_again = self.db.connect().execute("SELECT version FROM knowledge_nodes WHERE id=?", (knowledge_id,)).fetchone()
        self.assertEqual(int(version["version"]), int(version_again["version"]))

    def test_tms_in_alone_does_not_publish_proposed_claim_as_fact(self) -> None:
        self._evidence("evd-unverified")
        self._claim("clm-unverified", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-unverified",
                       source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-unverified", "evd-unverified", "g-unverified", "dep-unverified")
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        state = read_claim_state(self.db, "bank-b", "clm-unverified")
        self.assertTrue(state["proof_current"])
        self.assertFalse(state["verified"])
        self.assertFalse(claim_selectable(self.db, "bank-b", "clm-unverified"))
        knowledge_id = self._knowledge(["clm-unverified"], aggregation=None)
        view = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertFalse(view["verified"])
        self.assertIsNone(view["text"])

    def test_local_verified_claim_and_revoked_evidence_are_checked_live(self) -> None:
        self._support("evd-local", "clm-local", "bank-b", "dep-local")
        with self.db.transaction() as conn:
            conn.execute("DELETE FROM cross_bank_dependency WHERE consumer_instance_id='clm-local'")
        self.assertTrue(claim_selectable(self.db, "bank-b", "clm-local"))
        self.assertFalse(claim_selectable(self.db, "bank-c", "clm-local"))
        knowledge_id = self._knowledge(["clm-local"], aggregation=None)
        self.assertTrue(project_knowledge(self.db, agent_id="agent:ops", knowledge_id=knowledge_id)["verified"])
        EvidenceObjectStore(self.db).assess("local-clm-local", state="revoked", actor="fixture-reviewer")
        self.assertFalse(claim_selectable(self.db, "bank-b", "clm-local"))
        view = project_knowledge(self.db, agent_id="agent:ops", knowledge_id=knowledge_id)
        self.assertFalse(view["verified"])
        self.assertIsNone(view["text"])

    def test_claim_revision_invalidates_older_verification_record(self) -> None:
        self._support("evd-revision", "clm-revision", "bank-b", "dep-revision")
        self.assertTrue(claim_selectable(self.db, "bank-b", "clm-revision"))
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET version=version+1 WHERE id='clm-revision'")
        self.assertTrue(read_claim_state(self.db, "bank-b", "clm-revision")["proof_current"])
        self.assertFalse(claim_selectable(self.db, "bank-b", "clm-revision"))

    def test_expired_grant_matches_a_missing_row(self) -> None:
        self._support("evd-1", "clm-1", "bank-b", "dep-exp")
        knowledge_id = self._knowledge(["clm-1"], aggregation=None)
        record_sync(self.db, knowledge_id)
        with self.db.transaction() as conn:
            conn.execute("UPDATE agent_grants SET expires_at='2020-01-01T00:00:00Z' WHERE agent_id='agent:link'")
        hidden = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        missing = project_knowledge(self.db, agent_id="agent:link", knowledge_id="missing-knowledge")
        self._same_shape(hidden, missing)
        self.assertNotIn("clm-1", json.dumps(hidden))
        self.assertNotIn("evd-1", json.dumps(hidden))
        self.assertNotIn("synthetic-body-evd-1", json.dumps(hidden))
        fragment = agent_fragment(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertFalse(fragment["visible"])
        self.assertFalse(fragment["verified"])
        self.assertIsNone(fragment["text"])

    def test_many_claims_follow_the_declared_aggregation(self) -> None:
        self._support("evd-1", "clm-1", "bank-b", "dep-m1")
        self._support("evd-2", "clm-2", "bank-b", "dep-m2")
        all_id = self._knowledge(["clm-1", "clm-2"], aggregation="all")
        record_sync(self.db, all_id)
        both = project_knowledge(self.db, agent_id="agent:link", knowledge_id=all_id)
        self.assertTrue(both["verified"])
        self.assertEqual(both["aggregation"], "all")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        process_bank(self.db, "bank-b")
        record_sync(self.db, all_id)
        partial = project_knowledge(self.db, agent_id="agent:link", knowledge_id=all_id)
        self.assertFalse(partial["verified"])
        self.assertIsNone(partial["belief"])
        unknown_id = self._knowledge(["clm-1", "clm-2"], aggregation=None)
        record_sync(self.db, unknown_id)
        unknown = project_knowledge(self.db, agent_id="agent:link", knowledge_id=unknown_id)
        self.assertEqual(unknown["aggregation"], "unknown")
        self.assertFalse(unknown["verified"])
        self.assertEqual(unknown["sync_status"], "UNKNOWN")
        self.assertNotEqual(KnowledgeStore(self.db).get(unknown_id)["status"], "active")

    def test_cross_bank_denial_matches_a_missing_row(self) -> None:
        self._support("evd-1", "clm-1", "bank-b", "dep-x")
        knowledge_id = self._knowledge(["clm-1"], aggregation=None, description="public-summary")
        record_sync(self.db, knowledge_id)
        hidden = project_knowledge(self.db, agent_id="agent:narrow", knowledge_id=knowledge_id)
        missing = project_knowledge(self.db, agent_id="agent:narrow", knowledge_id="missing-knowledge")
        self._same_shape(hidden, missing)
        dumped = json.dumps(hidden)
        self.assertNotIn("clm-1", dumped)
        self.assertNotIn("evd-1", dumped)
        self.assertNotIn("public-summary", dumped)
        self.assertNotIn("synthetic-body-evd-1", dumped)

    def test_blocked_recovery_does_not_restore_verified_and_ignores_old_cache(self) -> None:
        self._support("evd-1", "clm-1", "bank-b", "dep-b")
        knowledge_id = self._knowledge(["clm-1"], aggregation=None)
        record_sync(self.db, knowledge_id)
        historical = self.db.connect().execute(
            """
            SELECT evaluation_id FROM claim_evaluation_record
            WHERE claim_instance_id='clm-1' AND evaluation_status='COMPLETED'
            ORDER BY created_at LIMIT 1
            """
        ).fetchone()
        revoked = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        with self.db.transaction() as conn:
            row = conn.execute("SELECT metadata_json FROM cross_bank_dependency WHERE consumer_instance_id='clm-1'").fetchone()
            meta = json.loads(row["metadata_json"])
            meta["inject_failure"] = "1"
            conn.execute("UPDATE cross_bank_dependency SET metadata_json=? WHERE consumer_instance_id='clm-1'", (json.dumps(meta),))
        statuses = [process_bank(self.db, "bank-b")["evaluations"][0]["evaluation_status"] for _ in range(3)]
        self.assertEqual(statuses, ["FAILED", "FAILED", "BLOCKED"])
        cache = {"verified": True, "belief": "in", "body": "synthetic-body-evd-1", "text": "public-summary"}
        blocked = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id, cache=cache)
        fragment = agent_fragment(self.db, agent_id="agent:link", knowledge_id=knowledge_id, cache=cache)
        self.assertFalse(blocked["verified"])
        self.assertEqual(blocked["sync_status"], "BLOCKED")
        self.assertTrue(blocked["cache_rejected"])
        self.assertIsNone(blocked["body"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(blocked))
        self.assertFalse(fragment["verified"])
        self.assertIsNone(fragment["text"])
        self.assertEqual(fragment["sync_status"], blocked["sync_status"])
        old = get_evaluation(self.db, str(historical["evaluation_id"]), agent_id="agent:link")
        self.assertEqual(old["current_belief"], "IN")
        self.assertFalse(blocked["verified"])
        inbox = self.db.connect().execute(
            "SELECT processed_at FROM federation_inbox WHERE event_id=? AND consumer_bank_id='bank-b'",
            (revoked["event_id"],),
        ).fetchone()
        with self.db.transaction() as conn:
            row = conn.execute("SELECT metadata_json FROM cross_bank_dependency WHERE consumer_instance_id='clm-1'").fetchone()
            meta = json.loads(row["metadata_json"])
            meta.pop("inject_failure", None)
            conn.execute("UPDATE cross_bank_dependency SET metadata_json=? WHERE consumer_instance_id='clm-1'", (json.dumps(meta),))
        authorize_reprocess(
            self.db, operator_id="agent:ops", consumer_bank_id="bank-b", event_id=revoked["event_id"],
            reason="recheck downstream", expected_processed_at=str(inbox["processed_at"]),
            expected_source_revision=2, client=self.host.client,
        )
        process_bank(self.db, "bank-b")
        record_sync(self.db, knowledge_id)
        restored = project_knowledge(self.db, agent_id="agent:link", knowledge_id=knowledge_id, cache=cache)
        self.assertFalse(restored["verified"])
        self.assertIsNone(restored["belief"])
        self.assertEqual(KnowledgeStore(self.db).get(knowledge_id)["status"], "proposed")
        self.assertNotEqual(KnowledgeStore(self.db).get(knowledge_id)["status"], "active")
        remaining = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE claim_instance_id='clm-1' AND evaluation_status IN ('FAILED','BLOCKED')"
        ).fetchone()
        self.assertGreaterEqual(int(remaining["n"]), 3)


if __name__ == "__main__":
    unittest.main()
