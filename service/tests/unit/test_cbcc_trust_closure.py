# -*- coding: utf-8 -*-
"""Cross-bank currentness: multi-hop knowledge, HTTP projection, links and cases."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

for key in list(os.environ):
    if key.startswith("DSH_MEMORY") or key == "M2A81_CRASH":
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_association import confirm_case, list_cases, open_case, preview_case, propose_link, refresh_link
from cognitive_memory.cbcc_consistency import propagate
from cognitive_memory.cbcc_consistency import AnswerCache, project
from cognitive_memory.cbcc_downstream import apply_object_currentness, claim_selectable, mark_retrieval_candidate, project_knowledge, record_sync
from cognitive_memory.cbcc_federation import get_evaluation, process_bank, publish_source, read_claim_state, register_dependency, set_bank_lifecycle
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.knowledge.models import KnowledgeKind
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.retrieval.pipeline import run_retrieve
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import LOCAL_VERIFIED
from tests.support import seed_evidence


class TrustClosureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b", "bank-c"):
                conn.execute(
                    "INSERT OR IGNORE INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?, ?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
        register_agent(self.db, agent_id="agent:link", display_name="link")
        issue_grant(self.db, "agent:link", permissions=["memory.read", "memory.write"], banks=["bank-a", "bank-b", "bank-c"], expires_in_sec=3600)
        register_agent(self.db, agent_id="agent:narrow", display_name="narrow")
        issue_grant(self.db, "agent:narrow", permissions=["memory.read"], banks=["bank-c"], expires_in_sec=3600)
        self.host = SingleHost(Path(self.tmp.name) / "trust")
        self.host.initialize()
        self.http = TestClient(self.ctx.app)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _support(self, eid: str, cid: str, bank: str) -> None:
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
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES (?, ?, 'v1', '{}', ?, ?, 'proposed', 'unverified', '{}', ?, ?)
                """,
                (cid, bank, "same-surface", "h-" + cid, now, now),
            )
        publish_source(self.db, source_bank_id="bank-a", source_object_ref=eid, source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id=bank, consumer_instance_id=cid,
            source_bank_id="bank-a", source_object_ref=eid, source_object_type="evidence",
            dependency_group_id="g", idempotency_key="dep-" + cid,
        )
        propagate(self.db, [bank], client=self.host.client, policy=LOCAL_VERIFIED)
        local_ref = seed_evidence(self.db, "local-" + cid, bank=bank)
        verified = ClaimStore(self.db).submit_verified(cid, evidence_refs=[local_ref], actor="fixture-reviewer")
        self.assertTrue(verified["ok"], verified)

    def _beliefs(self) -> list:
        return [
            tuple(row)
            for row in self.db.connect().execute(
                "SELECT node_id, status, home_bank_id FROM tms_beliefs ORDER BY node_id"
            ).fetchall()
        ]

    def test_knowledge_hop_follows_the_claim_gate_and_a_cycle_does_not(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        lower = KnowledgeStore(self.db).from_claims(["clm-b"], name="lower", description="lower-text")
        lower_id = lower["knowledge"]["id"]
        record_sync(self.db, lower_id)
        upper = KnowledgeStore(self.db).propose(
            kind=KnowledgeKind.STRUCTURAL.value, name="upper", description="upper-text",
            payload={"source": "upstream"},
        )
        upper_id = upper["knowledge"]["id"]
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE knowledge_nodes SET validation_json=? WHERE id=?",
                (json.dumps({"aggregation": "all", "upstream_knowledge": [lower_id]}, sort_keys=True), upper_id),
            )
        record_sync(self.db, upper_id)
        view = project_knowledge(self.db, agent_id="agent:link", knowledge_id=upper_id)
        self.assertTrue(view["verified"])
        self.assertEqual(view["text"], "upper-text")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(view))
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        process_bank(self.db, "bank-b")
        record_sync(self.db, lower_id)
        record_sync(self.db, upper_id)
        after = project_knowledge(self.db, agent_id="agent:link", knowledge_id=upper_id)
        self.assertFalse(after["verified"])
        self.assertIsNone(after["belief"])
        self.assertNotEqual(after["belief"], False)
        left = KnowledgeStore(self.db).propose(kind=KnowledgeKind.STRUCTURAL.value, name="loop-a", payload={"source": "loop"})
        right = KnowledgeStore(self.db).propose(kind=KnowledgeKind.STRUCTURAL.value, name="loop-b", payload={"source": "loop"})
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE knowledge_nodes SET validation_json=? WHERE id=?",
                (json.dumps({"upstream_knowledge": [right["knowledge"]["id"]]}), left["knowledge"]["id"]),
            )
            conn.execute(
                "UPDATE knowledge_nodes SET validation_json=? WHERE id=?",
                (json.dumps({"upstream_knowledge": [left["knowledge"]["id"]]}), right["knowledge"]["id"]),
            )
        cycle = project_knowledge(self.db, agent_id="agent:link", knowledge_id=left["knowledge"]["id"])
        self.assertFalse(cycle["verified"])
        self.assertIn("cycle", cycle.get("reason_codes") or [])

    def test_http_current_projection_and_retrieval_are_not_verified_after_revoke(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm-b"], name="k", description="public-summary")
        knowledge_id = created["knowledge"]["id"]
        record_sync(self.db, knowledge_id)
        headers = {"x-memory-token": "node-token"}
        live = self.http.post("/api/v1/cognitive/current", headers=headers, json={"agent_id": "agent:link", "knowledge_id": knowledge_id})
        self.assertEqual(live.status_code, 200)
        self.assertTrue(live.json()["verified"])
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        stale = self.http.post("/api/v1/cognitive/current", headers=headers, json={"agent_id": "agent:link", "knowledge_id": knowledge_id})
        body = stale.json()
        self.assertFalse(body["verified"])
        self.assertIsNone(body["belief"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(body))
        denied = self.http.post("/api/v1/cognitive/current", headers=headers, json={"agent_id": "agent:narrow", "knowledge_id": knowledge_id})
        missing = self.http.post("/api/v1/cognitive/current", headers=headers, json={"agent_id": "agent:narrow", "knowledge_id": "missing"})
        self.assertEqual(denied.json()["visible"], missing.json()["visible"])
        self.assertNotIn("clm-b", json.dumps(denied.json()))
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO memories(id, type, status, content, metadata_json, created_at, updated_at)
                VALUES ('mem-1', 'semantic', 'active', 'synthetic-body-evd-1', ?, '2026-11-17T00:00:00Z', '2026-11-17T00:00:00Z')
                """,
                (json.dumps({"knowledge_id": knowledge_id, "bank_id": "bank-b"}),),
            )
        pack = run_retrieve(self.ctx.service, query="synthetic", force=True, semantic_assist=False)
        for item in pack.get("items") or []:
            self.assertFalse(item.get("verified"))
            self.assertNotEqual(item.get("currentness"), "current")
        self.assertNotIn("synthetic-body-evd-1", pack.get("brief") or "")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(pack.get("fragments") or []))
        held = mark_retrieval_candidate(
            {"content": "synthetic-body-evd-1", "metadata": {"knowledge_id": knowledge_id}},
            self.db,
            "agent:link",
        )
        self.assertFalse(held["verified"])
        self.assertIsNone(held["content"])

    def test_semantic_link_and_case_do_not_rewrite_either_bank(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET scope_json=? WHERE id='clm-c'", (json.dumps({"scope": "other"}),))
        before = self._beliefs()
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        self.assertTrue(link["visible"])
        self.assertFalse(link["merged"])
        self.assertEqual(link["relation_type"], "uncertain")
        self.assertEqual(self._beliefs(), before)
        hidden = propose_link(self.db, agent_id="agent:narrow", left_claim="clm-b", right_claim="clm-c")
        self.assertFalse(hidden["visible"])
        self.assertIsNone(hidden["count"])
        self.assertNotIn("clm-c", json.dumps(hidden))
        case = open_case(self.db, agent_id="agent:link", link_id=link["link_id"], owner_bank="bank-b")
        preview = preview_case(self.db, agent_id="agent:link", case_id=case["case_id"])
        self.assertFalse(preview["writes_other_bank"])
        done = confirm_case(self.db, agent_id="agent:link", case_id=case["case_id"], accept=True)
        self.assertEqual(done["case_status"], "resolved")
        self.assertFalse(done["writes_other_bank"])
        self.assertEqual(self._beliefs(), before)

    def test_same_surface_with_different_ast_is_not_exact(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE claims SET ast_json=? WHERE id='clm-b'",
                (json.dumps({"root": {"subject": "user", "predicate": "likes", "arguments": ["tea"]}}),),
            )
            conn.execute(
                "UPDATE claims SET ast_json=? WHERE id='clm-c'",
                (json.dumps({"root": {"subject": "user", "predicate": "likes", "arguments": ["coffee"]}}),),
            )
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        self.assertNotEqual(link["relation_type"], "exact")

    def test_case_owner_must_be_one_of_the_link_banks(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        rejected = open_case(self.db, agent_id="agent:link", link_id=link["link_id"], owner_bank="bank-a")
        self.assertFalse(rejected["visible"])
        count = self.db.connect().execute("SELECT COUNT(*) FROM cbcc_conflict_case").fetchone()[0]
        self.assertEqual(count, 0)

    def test_case_preview_rechecks_claim_versions_and_proof(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        case = open_case(self.db, agent_id="agent:link", link_id=link["link_id"], owner_bank="bank-b")
        self.assertEqual(preview_case(self.db, agent_id="agent:link", case_id=case["case_id"])["link_currentness"], "current")
        register_agent(self.db, agent_id="agent:case-reader", display_name="case reader")
        issue_grant(self.db, "agent:case-reader", permissions=["memory.read"], banks=["bank-b"], expires_in_sec=3600)
        limited = preview_case(self.db, agent_id="agent:case-reader", case_id=case["case_id"])
        self.assertEqual(limited["link_currentness"], "unknown")
        self.assertNotIn("clm-c", json.dumps(limited))
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET version=version+1 WHERE id='clm-c'")
        self.assertEqual(preview_case(self.db, agent_id="agent:link", case_id=case["case_id"])["link_currentness"], "stale")
        self.assertEqual(list_cases(self.db, agent_id="agent:link")["items"][0]["link_currentness"], "stale")
        self.assertEqual(list_cases(self.db, agent_id="agent:narrow")["count"], 0)

    def test_link_tracks_claim_versions_and_stales_on_revision_change(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET version=version+3 WHERE id='clm-b'")
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        row = self.db.connect().execute(
            "SELECT left_version, right_version FROM cbcc_semantic_link WHERE link_id=?", (link["link_id"],)
        ).fetchone()
        for key, claim_id in (("left_version", "clm-b"), ("right_version", "clm-c")):
            current = self.db.connect().execute("SELECT version FROM claims WHERE id=?", (claim_id,)).fetchone()
            self.assertEqual(int(row[key]), int(current["version"]))
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET version=version+1 WHERE id='clm-b'")
        refreshed = refresh_link(self.db, agent_id="agent:link", link_id=link["link_id"])
        self.assertTrue(refreshed["stale"])

    def test_consumer_can_read_derived_status_without_source_body(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm-b"], name="derived", description="derived-summary")
        register_agent(self.db, agent_id="agent:consumer", display_name="consumer")
        issue_grant(
            self.db, "agent:consumer", permissions=["memory.read"],
            banks=["bank-b"], expires_in_sec=3600,
        )
        view = project_knowledge(
            self.db, agent_id="agent:consumer", knowledge_id=created["knowledge"]["id"]
        )
        self.assertTrue(view["visible"])
        self.assertTrue(view["verified"])
        self.assertEqual(view["text"], "derived-summary")
        self.assertNotIn("evd-1", json.dumps(view))
        self.assertNotIn("synthetic-body-evd-1", json.dumps(view))

    def test_case_queue_does_not_reveal_the_other_bank(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self._support("evd-2", "clm-c", "bank-c")
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET scope_json=? WHERE id='clm-c'", (json.dumps({"scope": "other"}),))
        before = self._beliefs()
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-b", right_claim="clm-c")
        case = open_case(self.db, agent_id="agent:link", link_id=link["link_id"], owner_bank="bank-b")
        headers = {"x-memory-token": "node-token"}
        listed = self.http.post("/api/v1/cognitive/cases", headers=headers, json={"agent_id": "agent:link"})
        self.assertEqual(listed.status_code, 200)
        queue = listed.json()
        self.assertEqual(queue["count"], 1)
        self.assertEqual(queue["items"][0]["case_id"], case["case_id"])
        self.assertFalse(queue["items"][0]["writes_other_bank"])
        self.assertNotIn("clm-c", json.dumps(queue))
        preview = self.http.post(
            "/api/v1/cognitive/cases/preview",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"]},
        )
        self.assertFalse(preview.json()["writes_other_bank"])
        narrow = self.http.post("/api/v1/cognitive/cases", headers=headers, json={"agent_id": "agent:narrow"})
        self.assertEqual(narrow.json()["count"], 0)
        self.assertNotIn(case["case_id"], json.dumps(narrow.json()))
        self.assertNotIn("clm-b", json.dumps(narrow.json()))
        missing = self.http.post(
            "/api/v1/cognitive/cases/preview",
            headers=headers,
            json={"agent_id": "agent:narrow", "case_id": "missing"},
        )
        denied = self.http.post(
            "/api/v1/cognitive/cases/preview",
            headers=headers,
            json={"agent_id": "agent:narrow", "case_id": case["case_id"]},
        )
        self.assertEqual(denied.json()["visible"], missing.json()["visible"])
        self.assertIsNone(denied.json()["case_id"])
        self.assertNotIn("clm", json.dumps(denied.json()))
        done = self.http.post(
            "/api/v1/cognitive/cases/confirm",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"], "accept": True},
        )
        self.assertEqual(done.json()["case_status"], "resolved")
        self.assertFalse(done.json()["writes_other_bank"])
        self.assertEqual(self._beliefs(), before)
        planned = self.http.post(
            "/api/v1/cognitive/cases/plan",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"]},
        )
        self.assertEqual(planned.json()["apply"], "refused")
        self.assertEqual(planned.json()["ops"], [])
        self.assertFalse(planned.json()["writes_belief"])
        refused = self.http.post(
            "/api/v1/cognitive/cases/apply",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"]},
        )
        self.assertFalse(refused.json()["applied"])
        self.assertEqual(refused.json()["detail"], "case_plan_does_not_apply")
        self.assertEqual(self._beliefs(), before)
        hidden_plan = self.http.post(
            "/api/v1/cognitive/cases/plan",
            headers=headers,
            json={"agent_id": "agent:narrow", "case_id": case["case_id"]},
        )
        self.assertFalse(hidden_plan.json()["visible"])
        self.assertIsNone(hidden_plan.json()["case_id"])
        self.assertNotIn("clm", json.dumps(hidden_plan.json()))

    def test_object_envelope_uses_the_live_gate_not_the_stored_status(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm-b"], name="k", description="public-summary")
        knowledge_id = created["knowledge"]["id"]
        record_sync(self.db, knowledge_id)
        from cognitive_memory.governance.access import AccessContext
        from cognitive_memory.objects.read_model import CognitiveObjectStore

        store = CognitiveObjectStore(self.db)
        admin = AccessContext(kind="node", actor_id="node:admin", permissions=["memory.read"])
        live = store.get(knowledge_id, admin)
        self.assertTrue(live["verified"])
        self.assertEqual(live["currentness"], "current")
        self.assertEqual(live["content"], "public-summary")
        self.assertEqual(live["raw_status"], "validated")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(live))
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-1",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        stale = store.get(knowledge_id, admin)
        self.assertFalse(stale["verified"])
        self.assertEqual(stale["currentness"], "withheld")
        self.assertEqual(stale["raw_status"], "validated")
        process_bank(self.db, "bank-b")
        followed = store.get(knowledge_id, admin)
        self.assertEqual(followed["raw_status"], "proposed")
        self.assertEqual(followed["currentness"], "withheld")
        listed = store.list(admin, kind="Knowledge")
        row = next(item for item in listed["items"] if item["ref"]["authority_id"] == knowledge_id)
        self.assertEqual(row["currentness"], "withheld")
        self.assertFalse(row["verified"])
        held = apply_object_currentness(
            self.db,
            {"ref": {"kind": "Evidence", "authority_id": "evd-1", "bank_id": "bank-a"}, "content": "synthetic-body-evd-1"},
            agent_id=None,
        )
        self.assertEqual(held["currentness"], "withheld")
        self.assertFalse(held["verified"])

    def test_cache_answer_selection_and_history_do_not_restore_revoked_text(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        self.assertTrue(claim_selectable(self.db, "bank-b", "clm-b"))
        cache = AnswerCache()
        cache.put("bank-b", "clm-b", 1, {"belief": "in", "body": "synthetic-body-evd-1", "evidence_id": "evd-1"})
        live = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-b", cache=cache, generation=1)
        self.assertEqual(live["belief"], "in")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-1",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        stale = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-b", cache=cache, generation=1)
        self.assertIsNone(stale["body"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(stale))
        self.assertFalse(claim_selectable(self.db, "bank-b", "clm-b"))
        self.assertFalse(claim_selectable(self.db, "bank-b", "local-claim-without-dependency"))
        row = self.db.connect().execute(
            "SELECT evaluation_id FROM claim_evaluation_record ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if row is not None:
            view = get_evaluation(self.db, str(row["evaluation_id"]), agent_id="agent:link")
            self.assertTrue(view["historical_record"])
            self.assertFalse(view["current_authority"])


    def test_suspended_bank_and_polarity_link_do_not_restore_beliefs(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        before = self._beliefs()
        set_bank_lifecycle(self.db, "bank-a", "suspended", reason="operator")
        state = read_claim_state(self.db, "bank-b", "clm-b")
        self.assertFalse(state["verified"])
        self.assertIsNone(state["current_belief"])
        self.assertNotEqual(state["current_belief"], False)
        self.assertEqual(self._beliefs(), before)
        now = "2026-11-17T00:00:00Z"
        positive = json.dumps({"root": {"subject": "user", "predicate": "likes", "arguments": ["tea"], "negated": False}})
        negative = json.dumps({"root": {"subject": "user", "predicate": "likes", "arguments": ["tea"], "negated": True}})
        with self.db.transaction() as conn:
            for cid, bank, ast in (("clm-pos", "bank-b", positive), ("clm-neg", "bank-c", negative)):
                conn.execute(
                    """
                    INSERT INTO claims(
                      id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                      verification_status, scope_json, created_at, updated_at
                    ) VALUES (?, ?, 'v1', ?, 'different-surface', ?, 'proposed', 'unverified', '{}', ?, ?)
                    """,
                    (cid, bank, ast, "h-" + cid, now, now),
                )
        link = propose_link(self.db, agent_id="agent:link", left_claim="clm-pos", right_claim="clm-neg")
        self.assertEqual(link["relation_type"], "contradicts")
        self.assertFalse(link["merged"])
        case = open_case(self.db, agent_id="agent:link", link_id=link["link_id"], owner_bank="bank-b")
        self.assertEqual(case["case_class"], "simultaneous_conflict")
        self.assertNotIn("clm-neg", case["note"])
        with self.db.transaction() as conn:
            conn.execute("UPDATE claims SET ast_json=? WHERE id='clm-neg'", (positive,))
        refreshed = refresh_link(self.db, agent_id="agent:link", link_id=link["link_id"])
        self.assertTrue(refreshed["stale"])
        self.assertFalse(refreshed["merged"])
        self.assertEqual(self._beliefs(), before)


if __name__ == "__main__":
    unittest.main()
