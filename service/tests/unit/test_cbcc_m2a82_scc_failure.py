# -*- coding: utf-8 -*-
"""SCC graph coverage and the BLOCKED human boundary, through process_bank."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import tracemalloc
import unittest
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY") or key == "M2A81_CRASH":
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_consistency import authorize_reprocess, project, propagate
from cognitive_memory.cbcc_federation import (
    FederationError,
    process_bank,
    propagate_hops,
    publish_source,
    read_claim_state,
    register_dependency,
    release_blocked_event,
)
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import HIGH_ASSURANCE, LOCAL_VERIFIED


def _child(data_dir: str, crash: str, bank: str) -> int:
    env = os.environ.copy()
    env.pop("M2A81_CRASH", None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("m2a81_worker.py")), data_dir, crash, bank],
        cwd=str(Path(__file__).resolve().parents[2]),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    return completed.returncode


class SccFailureTests(unittest.TestCase):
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
        issue_grant(
            self.db, "agent:link", permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c"], expires_in_sec=3600,
        )
        register_agent(self.db, agent_id="agent:ops", display_name="ops")
        issue_grant(
            self.db, "agent:ops", permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c"], expires_in_sec=3600,
        )
        register_agent(self.db, agent_id="agent:ops2", display_name="ops2")
        issue_grant(
            self.db, "agent:ops2", permissions=["memory.read", "memory.write"],
            banks=["bank-b"], expires_in_sec=3600,
        )
        register_agent(self.db, agent_id="agent:reader", display_name="reader")
        issue_grant(self.db, "agent:reader", permissions=["memory.read"], banks=["bank-b"], expires_in_sec=3600)
        register_agent(self.db, agent_id="agent:narrow", display_name="narrow")
        issue_grant(self.db, "agent:narrow", permissions=["memory.read", "memory.write"], banks=["bank-b"], expires_in_sec=3600)
        self.host = SingleHost(Path(self.tmp.name) / "trust")
        self.host.initialize()

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _evidence(self, eid: str, bank: str = "bank-a") -> None:
        now = "2026-11-17T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES (?, ?, 'synthetic', '', ?, 'partial', ?, '', 'test', 'support',
                         'unverified', '{}', '[]', ?, ?, ?)
                """,
                (eid, bank, "fp-" + eid, "ind-" + eid, json.dumps({"summary": "synthetic-body-" + eid}), now, now),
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

    def _depend(self, consumer_bank: str, consumer: str, source_bank: str, source: str, source_type: str, group: str, key: str) -> None:
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id=consumer_bank, consumer_instance_id=consumer,
            source_bank_id=source_bank, source_object_ref=source, source_object_type=source_type,
            dependency_group_id=group, idempotency_key=key,
        )

    def _publish_claim(self, bank: str, cid: str, revision: int = 1) -> None:
        publish_source(
            self.db, source_bank_id=bank, source_object_ref=cid, source_object_type="claim",
            revision=revision, lifecycle="active", belief="in",
        )

    def _belief(self, node: str) -> str | None:
        row = self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id=?", (node,)).fetchone()
        return None if row is None else str(row["status"])

    def _reopen(self) -> None:
        self.db.close()
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db

    def _run_banks(self, *banks: str) -> None:
        for bank in banks:
            process_bank(self.db, bank)

    def test_three_node_cycle_does_not_prove_itself(self) -> None:
        for cid, bank in (("clm-a", "bank-a"), ("clm-b", "bank-b"), ("clm-c", "bank-c")):
            self._claim(cid, bank)
            self._publish_claim(bank, cid)
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "ring", "tri-1")
        self._depend("bank-c", "clm-c", "bank-b", "clm-b", "claim", "ring", "tri-2")
        self._depend("bank-a", "clm-a", "bank-c", "clm-c", "claim", "ring", "tri-3")
        KnowledgeStore(self.db).from_claims(["clm-a"], name="k-tri")
        started = time.perf_counter()
        self._run_banks("bank-a", "bank-b", "bank-c")
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 5)
        for cid in ("clm-a", "clm-b", "clm-c"):
            self.assertEqual(self._belief(cid), "unknown", cid)
            self.assertFalse(read_claim_state(self.db, self._home(cid), cid)["verified"], cid)
        knowledge = KnowledgeStore(self.db).list()[0]
        self.assertNotEqual(knowledge["status"], "validated")
        self.assertNotEqual(knowledge["status"], "active")
        self._run_banks("bank-a", "bank-b", "bank-c")
        settled = [process_bank(self.db, bank)["applied"] for bank in ("bank-a", "bank-b", "bank-c")]
        self.assertEqual(settled, [[], [], []])
        notices = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchone()
        self.assertGreater(int(notices["n"]), 0)

    def _home(self, cid: str) -> str:
        row = self.db.connect().execute("SELECT bank_id FROM claims WHERE id=?", (cid,)).fetchone()
        return str(row["bank_id"])

    def test_two_components_stay_independent(self) -> None:
        for cid, bank in (("clm-a", "bank-a"), ("clm-b", "bank-b"), ("clm-c", "bank-c"), ("clm-d", "bank-c")):
            self._claim(cid, bank)
            self._publish_claim(bank, cid)
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "scc1", "duo-1")
        self._depend("bank-a", "clm-a", "bank-b", "clm-b", "claim", "scc1", "duo-2")
        self._depend("bank-c", "clm-d", "bank-c", "clm-c", "claim", "scc2", "duo-3")
        self._depend("bank-c", "clm-c", "bank-c", "clm-d", "claim", "scc2", "duo-4")
        self._evidence("evd-a")
        self._evidence("evd-c")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-a", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-c", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "support-a", "duo-ea")
        self._depend("bank-c", "clm-c", "bank-a", "evd-c", "evidence", "support-c", "duo-ec")
        self._run_banks("bank-a", "bank-b", "bank-c")
        self.assertEqual(self._belief("clm-a"), "in")
        self.assertEqual(self._belief("clm-c"), "in")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-a", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._run_banks("bank-a", "bank-b", "bank-c")
        self.assertEqual(self._belief("clm-a"), "unknown")
        self.assertEqual(self._belief("clm-b"), "unknown")
        self.assertEqual(self._belief("clm-c"), "in")
        self.assertEqual(self._belief("clm-d"), "in")
        self._run_banks("bank-a", "bank-b", "bank-c")
        self.assertEqual(self._belief("clm-c"), "in")
        self.assertEqual(self._belief("clm-d"), "in")

    def test_alternate_evidence_survives_one_revocation(self) -> None:
        self._claim("clm-a", "bank-a")
        self._claim("clm-b", "bank-b")
        self._publish_claim("bank-a", "clm-a")
        self._publish_claim("bank-b", "clm-b")
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "cycle", "alt-1")
        self._depend("bank-a", "clm-a", "bank-b", "clm-b", "claim", "cycle", "alt-2")
        self._evidence("evd-1")
        self._evidence("evd-2")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-a", "clm-a", "bank-a", "evd-1", "evidence", "e1", "alt-e1")
        self._depend("bank-a", "clm-a", "bank-a", "evd-2", "evidence", "e2", "alt-e2")
        self._run_banks("bank-a", "bank-b")
        self.assertEqual(self._belief("clm-a"), "in")
        self.assertEqual(self._belief("clm-b"), "in")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._run_banks("bank-a", "bank-b")
        self.assertEqual(self._belief("clm-a"), "in")
        self.assertEqual(self._belief("clm-b"), "in")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-2", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._run_banks("bank-a", "bank-b")
        self.assertEqual(self._belief("clm-a"), "unknown")
        self.assertEqual(self._belief("clm-b"), "unknown")
        refs = [
            str(row["source_object_ref"])
            for row in self.db.connect().execute(
                "SELECT source_object_ref, source_object_type FROM cross_bank_dependency WHERE consumer_instance_id='clm-a'"
            ).fetchall()
        ]
        self.assertIn("evd-1", refs)
        self.assertIn("evd-2", refs)
        self.assertIn("clm-b", refs)

    def test_budgets_do_not_publish_an_unverified_in(self) -> None:
        for cid, bank in (("clm-a", "bank-a"), ("clm-b", "bank-b"), ("clm-c", "bank-c")):
            self._claim(cid, bank)
            self._publish_claim(bank, cid)
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "ring", "bud-1")
        self._depend("bank-c", "clm-c", "bank-b", "clm-b", "claim", "ring", "bud-2")
        self._depend("bank-a", "clm-a", "bank-c", "clm-c", "claim", "ring", "bud-3")
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO tms_beliefs(node_id, status, reason_codes_json, updated_at, home_bank_id, belief_instance_id) VALUES ('clm-a', 'in', '[]', '2026-11-17T00:00:00Z', 'bank-a', 'belief-old')"
            )
        first = process_bank(self.db, "bank-a", budget_leaves=1)
        self.assertTrue(any(item.get("evaluation_status") == "BUDGET_EXCEEDED" for item in first["evaluations"]))
        self.assertEqual(self._belief("clm-a"), "in")
        self.assertFalse(read_claim_state(self.db, "bank-a", "clm-a")["verified"])
        inbox = self.db.connect().execute(
            "SELECT result FROM federation_inbox WHERE consumer_bank_id='bank-a'"
        ).fetchall()
        self.assertTrue(inbox)
        self.assertNotIn("APPLIED", {str(row["result"]) for row in inbox})
        process_bank(self.db, "bank-a", budget_leaves=64)
        process_bank(self.db, "bank-b", budget_leaves=64)
        process_bank(self.db, "bank-c", budget_leaves=64)
        self.assertEqual(self._belief("clm-a"), "unknown")
        self._claim("clm-hop", "bank-b")
        self._claim("clm-tail", "bank-c")
        self._evidence("evd-hop")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-hop", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-hop", "bank-a", "evd-hop", "evidence", "hop", "bud-hop")
        self._publish_claim("bank-b", "clm-hop", revision=1)
        self._depend("bank-c", "clm-tail", "bank-b", "clm-hop", "claim", "hop", "bud-tail")
        hops = propagate_hops(self.db, ["bank-b", "bank-c"], max_depth=1, max_claims=10)
        self.assertEqual(hops["hops"][1]["evaluation_status"], "BUDGET_EXCEEDED")
        self.assertFalse(hops["hops"][1]["wrote_belief"])
        self.assertNotEqual(self._belief("clm-tail"), "in")
        self._claim("clm-meter", "bank-b")
        self._claim("clm-other", "bank-c")
        self._evidence("evd-meter")
        self._evidence("evd-other")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-meter", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-other", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-meter", "bank-a", "evd-meter", "evidence", "meter", "bud-meter")
        self._depend("bank-c", "clm-other", "bank-a", "evd-other", "evidence", "other", "bud-other")
        capped = propagate_hops(self.db, ["bank-b", "bank-c"], max_depth=8, max_claims=1)
        self.assertFalse(capped["hops"][1]["wrote_belief"])
        self.assertNotEqual(self._belief("clm-other"), "in")
        bare = process_bank(self.db, "bank-a", timeout_ms=0)
        self.assertNotEqual(self._belief("clm-a"), "in")
        self.assertIsNotNone(bare)

    def test_hidden_node_is_not_support_and_is_not_named(self) -> None:
        self._claim("clm-secret", "bank-a")
        self._claim("clm-local", "bank-b")
        self._publish_claim("bank-a", "clm-secret")
        self._publish_claim("bank-b", "clm-local")
        self._evidence("evd-secret")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-secret", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-a", "clm-secret", "bank-a", "evd-secret", "evidence", "secret", "hid-e")
        self._depend("bank-b", "clm-local", "bank-a", "clm-secret", "claim", "cycle", "hid-1")
        self._depend("bank-a", "clm-secret", "bank-b", "clm-local", "claim", "cycle", "hid-2")
        self._run_banks("bank-a", "bank-b")
        self.assertEqual(self._belief("clm-local"), "in")
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE agent_grants SET banks_json=? WHERE agent_id=?",
                (json.dumps(["bank-b"]), "agent:link"),
            )
        result = process_bank(self.db, "bank-b")
        self.assertNotEqual(self._belief("clm-local"), "in")
        rendered = json.dumps(result)
        self.assertNotIn("clm-secret", rendered)
        self.assertNotIn("evd-secret", rendered)
        self.assertNotIn("synthetic-body-evd-secret", rendered)
        viewed = project(self.db, agent_id="agent:narrow", bank="bank-b", claim_id="clm-local")
        dumped = json.dumps(viewed)
        self.assertNotIn("clm-secret", dumped)
        self.assertNotIn("evd-secret", dumped)
        self.assertNotIn("synthetic-body-evd-secret", dumped)
        self.assertNotEqual(viewed.get("belief"), "in")

    def test_three_failures_block_until_an_authorized_reprocess(self) -> None:
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "blk-1")
        KnowledgeStore(self.db).from_claims(["clm-1"], name="k-block")
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        self.assertEqual(self._belief("clm-1"), "in")
        revoked = publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        with self.db.transaction() as conn:
            row = conn.execute("SELECT metadata_json FROM cross_bank_dependency WHERE consumer_instance_id='clm-1'").fetchone()
            meta = json.loads(row["metadata_json"])
            meta["inject_failure"] = "1"
            conn.execute(
                "UPDATE cross_bank_dependency SET metadata_json=? WHERE consumer_instance_id='clm-1'",
                (json.dumps(meta),),
            )
        seen = []
        for _ in range(3):
            result = process_bank(self.db, "bank-b")
            seen.append(result["evaluations"][0]["evaluation_status"])
        self.assertEqual(seen, ["FAILED", "FAILED", "BLOCKED"])
        rows = self.db.connect().execute(
            """
            SELECT evaluation_status, retry_count, failure_reason
            FROM claim_evaluation_record
            WHERE claim_instance_id='clm-1' AND failure_reason='injected_failure'
            ORDER BY created_at, evaluation_id
            """
        ).fetchall()
        self.assertEqual([str(row["evaluation_status"]) for row in rows], ["FAILED", "FAILED", "BLOCKED"])
        self.assertEqual([int(row["retry_count"]) for row in rows], [1, 2, 3])
        self.assertTrue(all(str(row["failure_reason"]) == "injected_failure" for row in rows))
        inbox = self.db.connect().execute(
            "SELECT result, processed_at FROM federation_inbox WHERE event_id=? AND consumer_bank_id='bank-b'",
            (revoked["event_id"],),
        ).fetchone()
        self.assertEqual(str(inbox["result"]), "BLOCKED")
        kept = self._eval_count()
        process_bank(self.db, "bank-b")
        self.assertEqual(self._eval_count(), kept)
        self.assertEqual(self._belief("clm-1"), "in")
        gate = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertFalse(gate["verified"])
        self.assertIsNone(gate["current_belief"])
        self.assertEqual(gate["propagation_status"], "human_required")
        viewed = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
        self.assertNotEqual(viewed.get("belief"), "in")
        self.assertIsNone(viewed.get("body"))
        self.assertNotIn("synthetic-body-evd-1", json.dumps(viewed))
        hidden = project(self.db, agent_id="agent:none", bank="bank-b", claim_id="clm-1")
        self.assertFalse(hidden["visible"])
        self.assertNotIn("evd-1", json.dumps(hidden))
        with self.db.transaction() as conn:
            row = conn.execute("SELECT metadata_json FROM cross_bank_dependency WHERE consumer_instance_id='clm-1'").fetchone()
            meta = json.loads(row["metadata_json"])
            meta.pop("inject_failure", None)
            conn.execute(
                "UPDATE cross_bank_dependency SET metadata_json=? WHERE consumer_instance_id='clm-1'",
                (json.dumps(meta),),
            )
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "in")
        self.assertEqual(self._eval_count(), kept)
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        knowledge = KnowledgeStore(self.db).list()[0]
        self.assertEqual(knowledge["status"], "proposed")
        self.assertNotEqual(knowledge["status"], "active")
        self.assertEqual(knowledge["validation"]["propagation_status"], "human_required")
        stamp = str(inbox["processed_at"])
        with self.assertRaises(FederationError) as denied:
            authorize_reprocess(
                self.db, operator_id="agent:reader", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="reader", expected_processed_at=stamp, expected_source_revision=2, client=self.host.client,
            )
        self.assertEqual(denied.exception.code, "bank_denied")
        with self.db.transaction() as conn:
            conn.execute("UPDATE agent_grants SET expires_at='2020-01-01T00:00:00Z' WHERE agent_id='agent:ops'")
        with self.assertRaises(FederationError) as expired:
            authorize_reprocess(
                self.db, operator_id="agent:ops", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="expired", expected_processed_at=stamp, expected_source_revision=2, client=self.host.client,
            )
        self.assertEqual(expired.exception.code, "grant_expired")
        with self.assertRaises(FederationError) as missing:
            authorize_reprocess(
                self.db, operator_id="agent:ops2", consumer_bank_id="bank-b", event_id="missing-event",
                reason="missing", expected_processed_at=stamp, expected_source_revision=2, client=self.host.client,
            )
        self.assertEqual(missing.exception.code, "event_not_found")
        with self.assertRaises(FederationError) as stale:
            authorize_reprocess(
                self.db, operator_id="agent:ops2", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="old revision", expected_processed_at=stamp, expected_source_revision=1, client=self.host.client,
            )
        self.assertEqual(stale.exception.code, "stale_revision")
        with self.assertRaises(FederationError) as untrusted:
            authorize_reprocess(
                self.db, operator_id="agent:ops2", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="high assurance", expected_processed_at=stamp, expected_source_revision=2,
                client=self.host.client, policy=HIGH_ASSURANCE,
            )
        self.assertEqual(untrusted.exception.code, "trust_refused")
        with self.assertRaises(FederationError) as direct:
            release_blocked_event(
                self.db, operator_id="agent:ops2", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="no decision", expected_processed_at=stamp, expected_source_revision=2, decision=None,
            )
        self.assertEqual(direct.exception.code, "trust_refused")
        self.assertEqual(str(self._inbox(revoked["event_id"])["result"]), "BLOCKED")
        errors: list[str] = []
        accepted: list[dict] = []
        barrier = threading.Barrier(2)

        def _race(operator: str) -> None:
            barrier.wait()
            try:
                accepted.append(authorize_reprocess(
                    self.db, operator_id=operator, consumer_bank_id="bank-b", event_id=revoked["event_id"],
                    reason="release", expected_processed_at=stamp, expected_source_revision=2, client=self.host.client,
                ))
            except FederationError as exc:
                errors.append(exc.code)

        threads = [threading.Thread(target=_race, args=(item,)) for item in ("agent:ops2", "agent:link")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(accepted), 1, errors)
        self.assertEqual(errors, ["conflict"])
        self.assertEqual(self._belief("clm-1"), "in")
        self.assertFalse(accepted[0]["idempotent"])
        repeat = authorize_reprocess(
            self.db, operator_id="agent:ops2", consumer_bank_id="bank-b", event_id=revoked["event_id"],
            reason="release", expected_processed_at=accepted[0]["processed_at"], expected_source_revision=2,
            client=self.host.client,
        )
        self.assertTrue(repeat["idempotent"])
        self.assertEqual(self._belief("clm-1"), "in")
        self._reopen()
        self.assertEqual(_child(self.tmp.name, "during_eval", "bank-b"), 90)
        self._reopen()
        crashed = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertFalse(crashed["verified"])
        self.assertNotEqual(crashed["current_belief"], "in")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "unknown")
        self.assertFalse(read_claim_state(self.db, "bank-b", "clm-1")["verified"])
        final_view = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
        self.assertNotEqual(final_view.get("belief"), "in")
        self.assertIsNone(final_view.get("body"))
        knowledge = KnowledgeStore(self.db).list()[0]
        self.assertEqual(knowledge["status"], "proposed")
        self.assertNotEqual(knowledge["status"], "active")
        remaining = self.db.connect().execute(
            "SELECT evaluation_status FROM claim_evaluation_record WHERE claim_instance_id='clm-1' AND evaluation_status IN ('FAILED', 'BLOCKED')"
        ).fetchall()
        self.assertEqual(len(remaining), 3)
        audits = self.db.connect().execute(
            "SELECT decision, detail_json FROM agent_audit WHERE action='cbcc.reprocess'"
        ).fetchall()
        self.assertTrue(any(str(row["decision"]) == "allow" for row in audits))
        self.assertTrue(any("injected_failure" not in str(row["detail_json"]) for row in audits))
        with self.assertRaises(FederationError) as applied:
            authorize_reprocess(
                self.db, operator_id="agent:link", consumer_bank_id="bank-b", event_id=revoked["event_id"],
                reason="again", expected_processed_at=str(self._inbox(revoked["event_id"])["processed_at"]),
                expected_source_revision=2, client=self.host.client,
            )
        self.assertEqual(applied.exception.code, "already_applied")

    def _eval_count(self) -> int:
        row = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM claim_evaluation_record WHERE claim_instance_id='clm-1'"
        ).fetchone()
        return int(row["n"])

    def _inbox(self, event_id: str):
        return self.db.connect().execute(
            "SELECT result, processed_at FROM federation_inbox WHERE event_id=? AND consumer_bank_id='bank-b'",
            (event_id,),
        ).fetchone()

    def test_measured_scc_and_recovery(self) -> None:
        for cid, bank in (("clm-a", "bank-a"), ("clm-b", "bank-b"), ("clm-c", "bank-c")):
            self._claim(cid, bank)
            self._publish_claim(bank, cid)
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "ring", "perf-1")
        self._depend("bank-c", "clm-c", "bank-b", "clm-b", "claim", "ring", "perf-2")
        self._depend("bank-a", "clm-a", "bank-c", "clm-c", "claim", "ring", "perf-3")
        tracemalloc.start()
        samples = []
        for revision in range(2, 32):
            publish_source(
                self.db, source_bank_id="bank-a", source_object_ref="clm-a", source_object_type="claim",
                revision=revision, lifecycle="active", belief="in",
            )
            started = time.perf_counter()
            self._run_banks("bank-a", "bank-b", "bank-c")
            samples.append((time.perf_counter() - started) * 1000)
        _current, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        ordered = sorted(samples)
        print("M2A82_PERF " + json.dumps({
            "n": len(samples),
            "nodes": 3,
            "edges": 3,
            "p50_ms": round(ordered[len(ordered) // 2], 3),
            "p95_ms": round(ordered[max(0, int(len(ordered) * 0.95) - 1)], 3),
            "p99_ms": round(ordered[max(0, int(len(ordered) * 0.99) - 1)], 3),
            "max_ms": round(ordered[-1], 3),
            "tracemalloc_peak_bytes": peak,
        }))
        self.assertEqual(self._belief("clm-a"), "unknown")


if __name__ == "__main__":
    unittest.main()
