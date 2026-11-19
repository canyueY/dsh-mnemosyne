# -*- coding: utf-8 -*-
"""Cross-bank currentness: multi-hop knowledge, HTTP projection, links and cases."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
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
from cognitive_memory.domain.models import ContextBuildIn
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

    def test_current_record_enters_fact_context_without_raw_evidence(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm-b"], name="k", description="public-summary")
        knowledge_id = created["knowledge"]["id"]
        record_sync(self.db, knowledge_id)
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO memories(id, type, status, content, metadata_json, created_at, updated_at)
                VALUES
                  ('mem-k', 'semantic', 'active', 'synthetic-body-evd-1', ?, '2026-11-17T00:00:00Z', '2026-11-17T00:00:00Z'),
                  ('mem-c', 'semantic', 'active', 'synthetic-claim-record', ?, '2026-11-17T00:00:00Z', '2026-11-17T00:00:00Z')
                """,
                (
                    json.dumps({"knowledge_id": knowledge_id, "bank_id": "bank-b"}),
                    json.dumps({"claim_id": "clm-b", "bank_id": "bank-b"}),
                ),
            )
        opened = run_retrieve(
            self.ctx.service, query="synthetic", force=True, semantic_assist=False, agent_id="agent:link"
        )
        by_id = {item["id"]: item for item in opened.get("items") or []}
        self.assertEqual(by_id["mem-k"]["content"], "public-summary")
        self.assertTrue(by_id["mem-k"]["verified"])
        self.assertEqual(by_id["mem-k"]["currentness"], "current")
        self.assertEqual(by_id["mem-c"]["content"], "synthetic-claim-record")
        self.assertTrue(by_id["mem-c"]["verified"])
        self.assertEqual(by_id["mem-c"]["currentness"], "current")
        rendered = json.dumps({"brief": opened.get("brief"), "fragments": opened.get("fragments"), "items": opened.get("items")})
        self.assertIn("public-summary", opened.get("brief") or "")
        self.assertNotIn("synthetic-body-evd-1", rendered)
        anonymous = run_retrieve(self.ctx.service, query="synthetic", force=True, semantic_assist=False)
        hidden = {item["id"]: item for item in anonymous.get("items") or []}
        self.assertIsNone(hidden["mem-k"]["content"])
        self.assertNotEqual(hidden["mem-k"]["currentness"], "current")
        self.assertNotIn("public-summary", anonymous.get("brief") or "")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(anonymous))
        built = self.ctx.service.build_context(ContextBuildIn(query="synthetic", agent_id="agent:link"))
        self.assertIn("public-summary", built.brief)
        self.assertNotIn("synthetic-body-evd-1", built.brief)
        http_pack = self.http.post(
            "/api/v1/retrieve",
            headers={"x-memory-token": "node-token"},
            json={"query": "synthetic", "force": True, "semantic_assist": False, "agent_id": "agent:link"},
        )
        self.assertEqual(http_pack.status_code, 200, http_pack.text)
        import importlib.util
        from pathlib import Path

        spec = importlib.util.spec_from_file_location(
            "ws_current_host",
            Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\tools\ws_current.py"),
        )
        host = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(host)
        shown = host.withhold_unverified(http_pack.json())
        shown_ids = {item["id"]: item for item in shown["items"]}
        self.assertEqual(shown_ids["mem-k"]["content"], "public-summary")
        self.assertEqual(shown_ids["mem-c"]["content"], "synthetic-claim-record")
        self.assertTrue(shown_ids["mem-c"]["verified"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(shown))
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-1",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        closed = run_retrieve(
            self.ctx.service, query="synthetic", force=True, semantic_assist=False, agent_id="agent:link"
        )
        after = {item["id"]: item for item in closed.get("items") or []}
        self.assertIsNone(after["mem-k"]["content"])
        self.assertIsNone(after["mem-c"]["content"])
        self.assertFalse(after["mem-k"]["verified"])
        self.assertFalse(after["mem-c"]["verified"])
        self.assertNotEqual(after["mem-k"]["currentness"], "current")
        self.assertNotEqual(after["mem-c"]["currentness"], "current")
        self.assertNotIn("public-summary", closed.get("brief") or "")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(closed))

    def test_loadable_relation_is_current_only_while_both_ends_are(self) -> None:
        self._support("evd-rel", "clm_rel", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm_rel"], name="k", description="public-summary")
        knowledge_id = created["knowledge"]["id"]
        record_sync(self.db, knowledge_id)
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO memory_relations(from_id, to_id, relation, note, created_at)
                VALUES (?, 'clm_rel', 'supports', 'link-note', '2026-11-17T00:00:00Z')
                """,
                (knowledge_id,),
            )
        from cognitive_memory.governance.access import AccessContext
        from cognitive_memory.objects.read_model import CognitiveObjectStore

        store = CognitiveObjectStore(self.db)
        admin = AccessContext(kind="node", actor_id="node:admin", permissions=["memory.read"])
        edge = store.relations(knowledge_id, admin)["items"][0]
        self.assertTrue(edge["verified"], edge)
        self.assertEqual(edge["currentness"], "current")
        self.assertEqual(edge["note"], "link-note")
        self.assertNotIn("synthetic-body-evd-rel", json.dumps(edge))
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-rel",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        closed = store.relations(knowledge_id, admin)["items"][0]
        self.assertFalse(closed["verified"])
        self.assertEqual(closed["currentness"], "withheld")
        self.assertIsNone(closed["note"])

    def test_mcp_knowledge_query_follows_the_live_gate(self) -> None:
        self._support("evd-1", "clm-b", "bank-b")
        created = KnowledgeStore(self.db).from_claims(["clm-b"], name="k", description="public-summary")
        knowledge_id = created["knowledge"]["id"]
        record_sync(self.db, knowledge_id)
        issued = issue_grant(
            self.db, "agent:link", permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c"], expires_in_sec=3600,
        )
        from cognitive_memory.mcp.server import _dispatch

        auth = {"agent_id": "agent:link", "agent_token": issued["agent_token"]}
        live = _dispatch(self.ctx.service, "knowledge.query", {**auth, "knowledge_id": knowledge_id})
        self.assertTrue(live["verified"])
        self.assertEqual(live["text"], "public-summary")
        self.assertNotIn("synthetic-body-evd-1", json.dumps(live))
        with self.db.transaction() as conn:
            conn.execute("UPDATE knowledge_nodes SET status='validated' WHERE id=?", (knowledge_id,))
            conn.execute(
                "UPDATE claims SET lifecycle='verified', verification_status='verified' WHERE id='clm-b'"
            )
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-1",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        stale = _dispatch(self.ctx.service, "knowledge.query", {**auth, "knowledge_id": knowledge_id})
        self.assertFalse(stale["verified"])
        self.assertIsNone(stale["text"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(stale))
        from cognitive_memory.cbcc_downstream import cached_projection, read_trust_metrics, remember_projection

        remember_projection(knowledge_id, "synthetic-body-evd-1", verified=True)
        cached = cached_projection(self.db, agent_id="agent:link", knowledge_id=knowledge_id)
        self.assertTrue(cached["cache_rejected"])
        self.assertIsNone(cached["text"])
        self.assertGreaterEqual(read_trust_metrics(self.db)["suspended_verified_projection"], 1)
        narrow = issue_grant(self.db, "agent:narrow", permissions=["memory.read"], banks=["bank-c"], expires_in_sec=3600)
        hidden = _dispatch(
            self.ctx.service,
            "knowledge.query",
            {"agent_id": "agent:narrow", "agent_token": narrow["agent_token"], "knowledge_id": knowledge_id},
        )
        self.assertFalse(hidden["visible"])
        self.assertIsNone(hidden["text"])
        self.assertNotIn("clm-b", json.dumps(hidden))
        self.assertNotIn("synthetic-body-evd-1", json.dumps(hidden))

    def test_temp_process_retrieve_reaches_the_host_filter(self) -> None:
        raw = tempfile.mkdtemp(prefix="m-fact-http-")
        ctx = build_context(data_dir=raw, token="rehearsal-token")
        saved = (self.db, self.ctx, self.host)
        self.db = ctx.db
        self.ctx = ctx
        self.host = SingleHost(Path(raw) / "trust")
        self.host.initialize()
        proc = None
        try:
            now = "2026-11-17T00:00:00Z"
            with self.db.transaction() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('bank-a', 'bank-a', '', '{}', ?, ?)",
                    (now, now),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('bank-b', 'bank-b', '', '{}', ?, ?)",
                    (now, now),
                )
            register_agent(self.db, agent_id="agent:link", display_name="link")
            issue_grant(self.db, "agent:link", permissions=["memory.read", "memory.write"], banks=["bank-a", "bank-b"], expires_in_sec=3600)
            self._support("evd-1", "clm-b", "bank-b")
            created = KnowledgeStore(self.db).from_claims(["clm-b"], name="k", description="public-summary")
            knowledge_id = created["knowledge"]["id"]
            record_sync(self.db, knowledge_id)
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO memories(id, type, status, content, metadata_json, created_at, updated_at)
                    VALUES ('mem-k', 'semantic', 'active', 'synthetic-body-evd-1', ?, ?, ?)
                    """,
                    (json.dumps({"knowledge_id": knowledge_id, "bank_id": "bank-b"}), now, now),
                )
            self.db.close()
            env = os.environ.copy()
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
            env.pop("DSH_MEMORY_DATA_DIR", None)
            proc = subprocess.Popen(
                [
                    sys.executable, "-m", "cognitive_memory.main",
                    "--data-dir", raw, "--port", "0", "--token", "rehearsal-token", "--no-dispatcher",
                ],
                cwd=str(Path(__file__).resolve().parents[2]),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            bound = ""
            output: list[str] = []
            deadline = time.time() + 25
            assert proc.stdout is not None
            while time.time() < deadline:
                line = proc.stdout.readline()
                if line:
                    output.append(line)
                    if line.startswith("DSH_MEMORY_BOUND "):
                        bound = line.split()[1].strip()
                        break
                elif proc.poll() is not None:
                    break
            self.assertTrue(bound, "".join(output))
            request = urllib.request.Request(
                f"http://{bound}/api/v1/retrieve",
                data=json.dumps({
                    "query": "synthetic",
                    "force": True,
                    "semantic_assist": False,
                    "agent_id": "agent:link",
                }).encode(),
                headers={"content-type": "application/json", "x-memory-token": "rehearsal-token"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=20) as response:
                pack = json.loads(response.read().decode())
            import importlib.util

            spec = importlib.util.spec_from_file_location(
                "ws_current_host_proc",
                Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\tools\ws_current.py"),
            )
            host = importlib.util.module_from_spec(spec)
            assert spec.loader is not None
            spec.loader.exec_module(host)
            shown = host.withhold_unverified(pack)
            by_id = {item["id"]: item for item in shown.get("items") or []}
            self.assertEqual(by_id["mem-k"]["content"], "public-summary")
            self.assertTrue(by_id["mem-k"]["verified"])
            self.assertEqual(by_id["mem-k"]["currentness"], "current")
            self.assertNotIn("synthetic-body-evd-1", json.dumps(shown))
            spec_read = importlib.util.spec_from_file_location(
                "cognitive_read_host_proc",
                Path(r"D:\HuaweiMoveData\Users\残月Y\Desktop\桌宠\modules\legacy\murasame\agent\tools\cognitive_read.py"),
            )
            reader = importlib.util.module_from_spec(spec_read)
            assert spec_read.loader is not None
            spec_read.loader.exec_module(reader)
            remote = reader.http_cognitive_remote(
                "http://" + bound, token="rehearsal-token", agent_id="agent:link",
            )
            queried = remote("knowledge.query", {"knowledge_id": knowledge_id})
            self.assertEqual(queried["text"], "public-summary")
            self.assertTrue(queried["verified"])
            searched = remote("memory.search", {"query": "synthetic"})
            contents = [item.get("content") for item in searched["items"]]
            self.assertIn("public-summary", contents)
            self.assertNotIn("synthetic-body-evd-1", contents)
            self.assertNotIn("synthetic-body-evd-1", json.dumps({"query": queried, "search": searched}))
            self.assertEqual(remote("claim.propose", {"content": "用户 喜欢 茶", "confirm": True})["verified"], False)
            with self.assertRaises(ValueError):
                reader.http_cognitive_remote(
                    r"C:\Users\残月Y\AppData\Local\Mnemosyne Memory Bank\data\memory.db",
                    token="rehearsal-token",
                    agent_id="agent:link",
                )
        finally:
            if self.db is not saved[0]:
                try:
                    self.db.close()
                except Exception:
                    pass
            self.db, self.ctx, self.host = saved
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
            import shutil
            shutil.rmtree(raw, ignore_errors=True)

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
        reviewed = self.http.post(
            "/api/v1/cognitive/cases/review",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"]},
        )
        self.assertTrue(reviewed.json()["reviewed"])
        self.assertEqual(reviewed.json()["apply"], "refused")
        self.assertFalse(reviewed.json()["writes_belief"])
        rolled = self.http.post(
            "/api/v1/cognitive/cases/rollback",
            headers=headers,
            json={"agent_id": "agent:link", "case_id": case["case_id"]},
        )
        self.assertFalse(rolled.json()["rolled_back"])
        self.assertEqual(rolled.json()["detail"], "nothing_applied")
        self.assertEqual(self._beliefs(), before)
        from cognitive_memory.cbcc_downstream import read_trust_metrics

        metrics = read_trust_metrics(self.db)
        self.assertIsInstance(metrics["stale_dependencies"], int)
        self.assertIsInstance(metrics["suspended_verified_projection"], int)
        from cognitive_memory.cbcc_downstream import cached_projection, remember_projection

        remember_projection("kn-missing", "public-summary", verified=True)
        rejected = cached_projection(self.db, agent_id="agent:link", knowledge_id="kn-missing")
        self.assertTrue(rejected["cache_rejected"])
        self.assertIsNone(rejected["text"])
        self.assertNotIn("public-summary", json.dumps(rejected))
        self.assertGreaterEqual(read_trust_metrics(self.db)["suspended_verified_projection"], 1)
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
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO memory_relations(from_id, to_id, relation, note, created_at) VALUES (?, ?, 'supports', ?, ?)",
                (knowledge_id, "clm-b", "synthetic-body-evd-1", "2026-11-17T00:00:00Z"),
            )
        linked = store.relations(knowledge_id, admin)
        edge = linked["items"][0]
        self.assertFalse(edge["verified"])
        self.assertEqual(edge["currentness"], "withheld")
        self.assertIsNone(edge["note"])
        self.assertNotIn("synthetic-body-evd-1", json.dumps(edge))
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-1",
            source_object_type="evidence", revision=2, lifecycle="revoked", belief="out",
        )
        stale = store.get(knowledge_id, admin)
        self.assertFalse(stale["verified"])
        self.assertEqual(stale["currentness"], "withheld")
        self.assertEqual(stale["raw_status"], "validated")
        stale_edge = store.relations(knowledge_id, admin)["items"][0]
        self.assertFalse(stale_edge["verified"])
        self.assertEqual(stale_edge["currentness"], "withheld")
        self.assertIsNone(stale_edge["note"])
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
