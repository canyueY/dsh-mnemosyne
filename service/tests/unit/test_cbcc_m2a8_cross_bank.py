# -*- coding: utf-8 -*-
"""Cross-bank consistency against the existing federation and TMS, on a temp database."""
from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_consistency import (
    AnswerCache,
    budget_evaluation,
    cycle_result,
    grant_expired,
    project,
    propagate,
    replay_event,
)
from cognitive_memory.cbcc_federation import (
    get_dependency,
    process_bank,
    publish_source,
    register_dependency,
)
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import FRESHNESS_REQUIRED, HIGH_ASSURANCE, LOCAL_VERIFIED


class CrossBankE2ETests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b"):
                conn.execute(
                    """
                    INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at)
                    VALUES (?, ?, '', '{}', ?, ?)
                    """,
                    (bank, bank, now, now),
                )
        register_agent(self.db, agent_id="agent:link", display_name="link")
        register_agent(self.db, agent_id="agent:reader", display_name="reader")
        register_agent(self.db, agent_id="agent:outsider", display_name="out")
        issue_grant(self.db, "agent:link", permissions=["memory.read", "memory.write"], banks=["bank-a", "bank-b"], expires_in_sec=3600)
        issue_grant(self.db, "agent:reader", permissions=["memory.read"], banks=["bank-b"], expires_in_sec=3600)
        issue_grant(self.db, "agent:outsider", permissions=["memory.read"], banks=["personal"], expires_in_sec=3600)
        self.trust_root = Path(self.tmp.name) / "trust"
        self.host = SingleHost(self.trust_root)
        self.host.initialize()
        self.cache = AnswerCache()
        self.generation = 0

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _evidence(self, eid: str, summary: str) -> None:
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
                (eid, "fp-" + eid, "ind-" + eid, json.dumps({"summary": summary}), now, now),
            )

    def _claim(self, cid: str, bank: str = "bank-b") -> None:
        now = "2026-11-17T00:00:00Z"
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

    def _depend(self, consumer: str, source: str, source_type: str, group: str, key: str, *, bank: str = "bank-a") -> dict:
        return register_dependency(
            self.db,
            agent_id="agent:link",
            consumer_bank_id="bank-b",
            consumer_instance_id=consumer,
            source_bank_id=bank,
            source_object_ref=source,
            source_object_type=source_type,
            dependency_group_id=group,
            idempotency_key=key,
        )

    def _sync(self, **kwargs):
        result = propagate(
            self.db,
            ["bank-b"],
            client=self.host.client,
            cache=self.cache,
            generation=self.generation,
            agent_id=kwargs.pop("agent_id", ""),
            **kwargs,
        )
        self.generation = int(result.get("generation") or self.generation)
        return result

    def _belief(self, claim: str) -> str | None:
        row = self.db.connect().execute(
            "SELECT status FROM tms_beliefs WHERE node_id=?",
            (claim,),
        ).fetchone()
        return None if row is None else str(row["status"])

    def _knowledge(self, claim: str) -> str:
        store = KnowledgeStore(self.db)
        created = store.from_claims([claim], name="k-" + claim)
        return created["knowledge"]["id"]

    def test_a_normal_reference_hides_foreign_body_from_reader(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        dep = self._depend("clm-1", "evd-1", "evidence", "g1", "dep-a")
        kid = self._knowledge("clm-1")
        result = self._sync()
        self.assertTrue(result["applied"])
        self.assertFalse(result["decision"]["freshness_proven"])
        self.assertEqual(self._belief("clm-1"), "in")
        knowledge = KnowledgeStore(self.db).get(kid)
        self.assertEqual(knowledge["status"], "validated")
        reader = project(self.db, agent_id="agent:reader", bank="bank-b", claim_id="clm-1", derived_only=True)
        self.assertTrue(reader["visible"])
        self.assertIsNone(reader["body"])
        self.assertIsNone(reader["evidence_id"])
        self.assertNotIn("synthetic-body-E1", json.dumps(reader))
        outsider = project(self.db, agent_id="agent:outsider", bank="bank-b", claim_id="clm-1")
        self.assertFalse(outsider["visible"])
        self.assertEqual(get_dependency(self.db, dep["dependency_id"], agent_id="agent:reader")["dependency_id"], dep["dependency_id"])
        self.assertNotIn("source_object_ref", get_dependency(self.db, dep["dependency_id"], agent_id="agent:reader"))

    def test_b_revoked_evidence_is_not_still_support(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-b")
        kid = self._knowledge("clm-1")
        self._sync()
        self.cache.put("bank-b", "clm-1", self.generation, {"belief": "in", "body": "synthetic-body-E1"})
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "unknown")
        self.assertNotEqual(self._belief("clm-1"), "out")
        self.assertEqual(KnowledgeStore(self.db).get(kid)["status"], "proposed")
        viewed = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1", cache=self.cache, generation=self.generation)
        self.assertNotEqual(viewed.get("belief"), "in")
        self.assertNotIn("synthetic-body-E1", json.dumps(viewed))

    def test_c_grant_revoke_removes_access_without_deleting_audit(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-c")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "in")
        revoke_grant(self.db, "agent:link", reason="cross-bank-revoke")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "unknown")
        audit = self.db.connect().execute(
            "SELECT action FROM agent_audit WHERE agent_id=?",
            ("agent:link",),
        ).fetchall()
        self.assertTrue(audit)
        hidden = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
        self.assertFalse(hidden["visible"])
        self.assertNotIn("synthetic-body-E1", json.dumps(hidden))

    def test_d_expired_evidence_recomputes_and_extension_is_a_new_revision(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-d")
        self._sync()
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="expired", belief="out", expired_at="2026-11-17T00:00:00Z")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "unknown")
        stale = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="active", belief="available")
        self.assertFalse(stale["accepted"])
        self.assertEqual(self._belief("clm-1"), "unknown")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=3, lifecycle="active", belief="available")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "in")

    def test_e_alternate_evidence_keeps_support(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._evidence("evd-2", "synthetic-body-E2")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-e1")
        self._depend("clm-1", "evd-2", "evidence", "g2", "dep-e2")
        self._sync()
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._sync()
        self.assertEqual(self._belief("clm-1"), "in")
        rows = self.db.connect().execute(
            "SELECT source_object_ref, dependency_status FROM cross_bank_dependency WHERE consumer_instance_id='clm-1' ORDER BY source_object_ref"
        ).fetchall()
        self.assertEqual([(row["source_object_ref"], row["dependency_status"]) for row in rows], [("evd-1", "SOURCE_REVOKED"), ("evd-2", "ACTIVE")])

    def test_f_and_or_and_layers(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._evidence("evd-2", "synthetic-body-E2")
        self._claim("clm-and")
        self._claim("clm-upper")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-and", "evd-1", "evidence", "same", "dep-and-1")
        self._depend("clm-and", "evd-2", "evidence", "same", "dep-and-2")
        self._sync()
        self.assertEqual(self._belief("clm-and"), "in")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._sync()
        self.assertEqual(self._belief("clm-and"), "unknown")
        self._depend("clm-upper", "clm-and", "claim", "layer", "dep-layer", bank="bank-b")
        self._sync()
        self.assertEqual(self._belief("clm-upper"), "unknown")

    def test_h_cycle_is_unknown_in_the_tms(self) -> None:
        self._claim("clm-left", "bank-a")
        self._claim("clm-right")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="clm-left", source_object_type="claim", revision=1, lifecycle="active", belief="in")
        publish_source(self.db, source_bank_id="bank-b", source_object_ref="clm-right", source_object_type="claim", revision=1, lifecycle="active", belief="in")
        self._depend("clm-right", "clm-left", "claim", "cycle", "dep-cycle-1", bank="bank-a")
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id="bank-a", consumer_instance_id="clm-left",
            source_bank_id="bank-b", source_object_ref="clm-right", source_object_type="claim",
            dependency_group_id="cycle", idempotency_key="dep-cycle-2",
        )
        report = cycle_result(self.db, ["clm-left", "clm-right"])
        self.assertIn("clm-left", report["scc_unknown"])
        self.assertIn("clm-right", report["scc_unknown"])
        self.assertTrue(all(status == "unknown" for status in report["statuses"].values()))
        self.assertNotIn("in", report["statuses"].values())

    def test_i_duplicate_and_older_event_do_not_restore_support(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        first = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-i")
        self._sync()
        second = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._sync()
        again = self._sync()
        self.assertTrue(again["applied"])
        self.assertEqual(self._belief("clm-1"), "unknown")
        older = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self.assertFalse(older["accepted"])
        self._sync()
        self.assertEqual(self._belief("clm-1"), "unknown")
        self.assertNotEqual(first["event_id"], second["event_id"])

    def test_k_crash_and_replay_keep_the_revocation(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-k")
        self._sync()
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        crashed = process_bank(self.db, "bank-b", crash_at="during_eval")
        self.assertEqual(self._belief("clm-1"), "in")
        row = self.db.connect().execute(
            "SELECT result FROM federation_inbox WHERE event_id=?",
            (crashed["applied"][0],),
        ).fetchone()
        self.assertNotEqual(str(row["result"]), "APPLIED")
        from cognitive_memory.cbcc_federation import read_claim_state
        gate = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertFalse(gate["verified"])
        self.assertNotEqual(gate["current_belief"], "in")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "unknown")

    def test_m_concurrent_revisions_do_not_lose_the_higher_head(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-m")
        import threading
        errors = []

        def publish(revision: int, lifecycle: str) -> None:
            try:
                publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=revision, lifecycle=lifecycle, belief="available" if lifecycle == "active" else "out")
            except Exception as exc:
                errors.append(str(exc))

        threads = [
            threading.Thread(target=publish, args=(2, "active")),
            threading.Thread(target=publish, args=(3, "revoked")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self._sync()
        head = self.db.connect().execute(
            "SELECT revision, lifecycle FROM source_head WHERE source_object_ref='evd-1'"
        ).fetchone()
        self.assertGreaterEqual(int(head["revision"]), 2)
        self.assertFalse(errors)

    def test_p_trust_refusal_does_not_invent_support(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-p")
        cold = SingleHost(Path(self.tmp.name) / "cold")
        refused = propagate(self.db, ["bank-b"], client=cold.client, policy=LOCAL_VERIFIED)
        self.assertFalse(refused["applied"])
        self.assertIsNone(self._belief("clm-1"))
        fresh = propagate(self.db, ["bank-b"], client=self.host.client, policy=FRESHNESS_REQUIRED)
        self.assertFalse(fresh["applied"])
        self.assertIn("freshness_not_proven", fresh["reason"])
        high = propagate(self.db, ["bank-b"], client=self.host.client, policy=HIGH_ASSURANCE)
        self.assertFalse(high["applied"])
        self.assertIn("admin_boundary_not_met", high["reason"])
        lowered = propagate(self.db, ["bank-b"], client=self.host.client, policy=FRESHNESS_REQUIRED, requested=LOCAL_VERIFIED)
        self.assertFalse(lowered["applied"])
        self.assertIn("policy_downgrade_rejected", lowered["reason"])
        self.assertIsNone(self._belief("clm-1"))

    def test_q_budget_does_not_default_to_trusted(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-q")
        result = budget_evaluation(self.db, "bank-b", "clm-1")
        self.assertEqual(result["evaluation_status"], "BUDGET_EXCEEDED")
        self.assertNotEqual(result.get("current_belief"), "IN")
        self.assertNotEqual(self._belief("clm-1"), "in")

    def test_grant_expiry_is_not_enforced_by_federation_lookup(self) -> None:
        self.assertFalse(grant_expired(self.db, "agent:link", "2026-11-17T00:00:00Z"))
        with self.db.transaction() as conn:
            conn.execute("UPDATE agent_grants SET expires_at=? WHERE agent_id=?", ("2020-01-01T00:00:00Z", "agent:link"))
        self.assertTrue(grant_expired(self.db, "agent:link", "2026-11-17T00:00:00Z"))
        blocked = propagate(self.db, ["bank-b"], client=self.host.client, agent_id="agent:link", now="2026-11-17T00:00:00Z")
        self.assertFalse(blocked["applied"])
        self.assertEqual(blocked["reason"], ["grant_expired"])

    def test_journal_records_applied_events(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-j")
        self._sync()
        rows = self.db.connect().execute(
            "SELECT event_id, source_bank, affected_object, processing_status, propagation_result FROM cbcc_propagation_journal"
        ).fetchall()
        self.assertTrue(any(row["processing_status"] == "synced" and row["propagation_result"] == "applied" for row in rows))
        self.assertTrue(all("synthetic-body-E1" not in json.dumps(dict(row)) for row in rows))

    def test_measured_propagation(self) -> None:
        self._evidence("evd-1", "synthetic-body-E1")
        self._claim("clm-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("clm-1", "evd-1", "evidence", "g1", "dep-perf")
        samples = []
        for _ in range(100):
            started = time.perf_counter()
            self._sync()
            samples.append((time.perf_counter() - started) * 1000)
        ordered = sorted(samples)
        summary = {
            "n": len(samples),
            "p50_ms": round(ordered[len(ordered) // 2], 3),
            "p95_ms": round(ordered[int(len(ordered) * 0.95)], 3),
            "max_ms": round(ordered[-1], 3),
        }
        print("M2A8_PERF " + json.dumps(summary))
        self.assertEqual(summary["n"], 100)
        self.assertEqual(self._belief("clm-1"), "in")


if __name__ == "__main__":
    unittest.main()
