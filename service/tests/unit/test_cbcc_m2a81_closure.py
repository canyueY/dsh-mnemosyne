# -*- coding: utf-8 -*-
"""Closure proofs: crash gate, grant expiry, and process_bank SCC."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY") or key == "M2A81_CRASH":
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_consistency import project, propagate
from cognitive_memory.cbcc_federation import (
    FederationError,
    _active_grant,
    get_dependency,
    grant_block_reason,
    process_bank,
    publish_source,
    read_claim_state,
    register_dependency,
)
from cognitive_memory.identity import issue_grant, register_agent
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.storage.single_host import SingleHost
from cognitive_memory.storage.trust_decision import LOCAL_VERIFIED


def _child(data_dir: str, crash: str, bank: str = "bank-b") -> int:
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


class ClosureTests(unittest.TestCase):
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

    def _depend(self, consumer_bank: str, consumer: str, source_bank: str, source: str, source_type: str, group: str, key: str) -> None:
        register_dependency(
            self.db, agent_id="agent:link", consumer_bank_id=consumer_bank, consumer_instance_id=consumer,
            source_bank_id=source_bank, source_object_ref=source, source_object_type=source_type,
            dependency_group_id=group, idempotency_key=key,
        )

    def _belief(self, node: str) -> str | None:
        row = self.db.connect().execute("SELECT status FROM tms_beliefs WHERE node_id=?", (node,)).fetchone()
        return None if row is None else str(row["status"])

    def _reopen(self) -> None:
        self.db.close()
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db

    def test_crash_window_is_not_a_verified_in_and_restart_recovers(self) -> None:
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "dep-crash")
        KnowledgeStore(self.db).from_claims(["clm-1"], name="k1")
        propagate(self.db, ["bank-b"], client=self.host.client, policy=LOCAL_VERIFIED)
        self.assertEqual(self._belief("clm-1"), "in")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._reopen()
        for crash in ("before_receive", "after_processing", "after_dependency", "during_eval"):
            self.assertEqual(_child(self.tmp.name, crash), 90, crash)
            self._reopen()
            gate = read_claim_state(self.db, "bank-b", "clm-1")
            self.assertFalse(gate["verified"], crash)
            self.assertNotEqual(gate["current_belief"], "in", crash)
            viewed = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
            self.assertNotEqual(viewed.get("belief"), "in", crash)
            self.assertNotIn("synthetic-body-evd-1", json.dumps(viewed))
            self.assertEqual(self._belief("clm-1"), "in", crash)
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "unknown")
        knowledge = KnowledgeStore(self.db).list()[0]
        self.assertEqual(knowledge["status"], "proposed")
        self.assertNotEqual(knowledge["status"], "active")
        final = read_claim_state(self.db, "bank-b", "clm-1")
        self.assertEqual(final["propagation_status"], "synced")
        self.assertEqual(final["current_belief"], "unknown")

    def test_later_phases_are_real_process_deaths(self) -> None:
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "dep-later")
        propagate(self.db, ["bank-b"], client=self.host.client)
        revision = 2
        for crash in ("after_claim", "before_knowledge", "before_applied", "after_commit", "before_cache"):
            publish_source(
                self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence",
                revision=revision, lifecycle="revoked", belief="out",
            )
            revision += 1
            self._reopen()
            self.assertEqual(_child(self.tmp.name, crash), 90, crash)
            self._reopen()
            self.assertNotEqual(read_claim_state(self.db, "bank-b", "clm-1")["current_belief"], "in", crash)
            process_bank(self.db, "bank-b")

    def test_retry_crash_then_normal_start_finishes(self) -> None:
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "dep-retry")
        propagate(self.db, ["bank-b"], client=self.host.client)
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=2, lifecycle="revoked", belief="out")
        self._reopen()
        self.assertEqual(_child(self.tmp.name, "during_eval"), 90)
        self.assertEqual(_child(self.tmp.name, "during_eval"), 90)
        self._reopen()
        self.assertFalse(read_claim_state(self.db, "bank-b", "clm-1")["verified"])
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "unknown")

    def test_expired_grant_is_rejected_below_the_helper(self) -> None:
        boundary = datetime(2026, 11, 17, tzinfo=timezone.utc)
        self.assertEqual(grant_block_reason({"revoked_at": None, "expires_at": "2026-11-17T00:00:00Z"}, now=boundary), "grant_expired")
        self.assertEqual(grant_block_reason({"revoked_at": None, "expires_at": "2026-11-17T00:00:01Z"}, now=boundary), "")
        self.assertEqual(grant_block_reason({"revoked_at": None, "expires_at": ""}, now=boundary), "grant_expiry_missing")
        self.assertEqual(grant_block_reason({"revoked_at": None, "expires_at": "yesterday"}, now=boundary), "grant_expiry_unreadable")
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "dep-exp")
        propagate(self.db, ["bank-b"], client=self.host.client)
        with self.db.transaction() as conn:
            conn.execute("UPDATE agent_grants SET expires_at=? WHERE agent_id=?", ("2020-01-01T00:00:00Z", "agent:link"))
        self.assertIsNone(_active_grant(self.db.connect(), "agent:link"))
        with self.assertRaises(FederationError) as denied:
            self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g2", "dep-exp-2")
        self.assertEqual(str(denied.exception), "grant_expired")
        with self.assertRaises(FederationError):
            get_dependency(self.db, "missing", agent_id="agent:link")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-1"), "unknown")
        self.assertFalse(read_claim_state(self.db, "bank-b", "clm-1")["verified"])
        viewed = project(self.db, agent_id="agent:link", bank="bank-b", claim_id="clm-1")
        self.assertFalse(viewed["visible"])

    def test_process_bank_scc_distinguishes_support_from_a_bare_cycle(self) -> None:
        self._claim("clm-a", "bank-a")
        self._claim("clm-b", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="clm-a", source_object_type="claim", revision=1, lifecycle="active", belief="in")
        publish_source(self.db, source_bank_id="bank-b", source_object_ref="clm-b", source_object_type="claim", revision=1, lifecycle="active", belief="in")
        self._depend("bank-b", "clm-b", "bank-a", "clm-a", "claim", "cycle", "scc-1")
        self._depend("bank-a", "clm-a", "bank-b", "clm-b", "claim", "cycle", "scc-2")
        process_bank(self.db, "bank-a")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-a"), "unknown")
        self.assertEqual(self._belief("clm-b"), "unknown")
        self._evidence("evd-1")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-a", "clm-a", "bank-a", "evd-1", "evidence", "external", "scc-ext")
        process_bank(self.db, "bank-a")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-a"), "in")
        self.assertEqual(self._belief("clm-b"), "in")
        self._claim("clm-c", "bank-c")
        publish_source(self.db, source_bank_id="bank-b", source_object_ref="clm-b", source_object_type="claim", revision=2, lifecycle="active", belief="in")
        self._depend("bank-c", "clm-c", "bank-b", "clm-b", "claim", "chain", "scc-chain")
        process_bank(self.db, "bank-c")
        self.assertEqual(self._belief("clm-c"), "in")

    def test_measured_read_gate(self) -> None:
        self._evidence("evd-1")
        self._claim("clm-1", "bank-b")
        publish_source(self.db, source_bank_id="bank-a", source_object_ref="evd-1", source_object_type="evidence", revision=1, lifecycle="active", belief="available")
        self._depend("bank-b", "clm-1", "bank-a", "evd-1", "evidence", "g1", "dep-perf")
        process_bank(self.db, "bank-b")
        samples = []
        for _ in range(100):
            started = time.perf_counter()
            read_claim_state(self.db, "bank-b", "clm-1")
            samples.append((time.perf_counter() - started) * 1000)
        ordered = sorted(samples)
        print("M2A81_PERF " + json.dumps({"n": 100, "p50_ms": round(ordered[50], 3), "p95_ms": round(ordered[95], 3), "max_ms": round(ordered[-1], 3)}))
        self.assertEqual(self._belief("clm-1"), "in")


if __name__ == "__main__":
    unittest.main()
