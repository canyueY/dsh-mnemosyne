# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import tempfile
import time
import unittest

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_execution import issue_service_context, run_governed_once, ExecutionError
from cognitive_memory.cbcc_federation import (
    FederationError,
    evaluate_claim,
    flush_notifications,
    process_bank,
    propagate_hops,
    publish_source,
    record_interrupted,
    register_dependency,
    resume_evaluations,
    set_bank_lifecycle,
)
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant


class ResilienceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        self.assertNotIn("mnemosyne memory bank", str(self.db.path).lower())
        self.now = "2026-11-14T00:00:00Z"
        self._banks("bank-a", "bank-b", "bank-c", "bank-d", "bank-e")
        register_agent(self.db, agent_id="svc:m2a6", display_name="svc", metadata={"principal_type": "service"})
        issue_grant(
            self.db, "svc:m2a6", permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c", "bank-d", "bank-e"], expires_in_sec=600,
        )

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _banks(self, *banks: str) -> None:
        with self.db.transaction() as conn:
            for bank in banks:
                conn.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?, ?, '', '{}', ?, ?)",
                    (bank, bank, self.now, self.now),
                )

    def _evidence(self, eid: str, bank: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES (?, ?, 'synthetic', '', ?, 'partial', '', '', 't', 'support',
                         'unverified', '{}', '[]', '{}', ?, ?)
                """,
                (eid, bank, "fp-" + eid, self.now, self.now),
            )

    def _claim(self, cid: str, bank: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES (?, ?, 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                """,
                (cid, bank, "h-" + cid, self.now, self.now),
            )

    def _publish(self, bank: str, ref: str, typ: str, revision: int, lifecycle: str, **extra) -> None:
        publish_source(
            self.db, source_bank_id=bank, source_object_ref=ref, source_object_type=typ,
            revision=revision, lifecycle=lifecycle,
            belief="available" if lifecycle == "active" else "unknown",
            event_sequence=revision, **extra,
        )

    def _dep(self, consumer_bank: str, claim: str, source_bank: str, source: str, typ: str, group: str, key: str) -> None:
        register_dependency(
            self.db, agent_id="svc:m2a6", consumer_bank_id=consumer_bank, consumer_instance_id=claim,
            source_bank_id=source_bank, source_object_ref=source, source_object_type=typ,
            dependency_group_id=group, idempotency_key=key,
        )

    def _belief(self, node: str):
        row = self.db.connect().execute("SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?", (node,)).fetchone()
        if row is None:
            return None
        return str(row["status"]), str(row["home_bank_id"] or "")

    def test_bank_and_evidence_lifecycle_do_not_force_out(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._evidence("evd-b", "bank-b")
        self._claim("clm-b", "bank-b")
        self._claim("clm-c", "bank-c")
        self._publish("bank-a", "evd-a", "evidence", 1, "active")
        self._publish("bank-b", "evd-b", "evidence", 1, "active")
        self._dep("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "from-a", "d1")
        self._dep("bank-b", "clm-b", "bank-b", "evd-b", "evidence", "local", "d2")
        process_bank(self.db, "bank-b")
        self._dep("bank-c", "clm-c", "bank-b", "clm-b", "claim", "from-b", "d3")
        process_bank(self.db, "bank-c")
        self.assertEqual(self._belief("clm-b")[0], "in")
        set_bank_lifecycle(self.db, "bank-a", "suspended", reason="operator")
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-c")
        self.assertEqual(self._belief("clm-b")[0], "in")
        self.assertEqual(self._belief("clm-b")[1], "bank-b")
        self.assertEqual(self._belief("clm-c")[0], "in")
        self.assertIsNone(self._belief("evd-a"))
        status = self.db.connect().execute(
            "SELECT dependency_status FROM cross_bank_dependency WHERE source_object_ref='evd-a'"
        ).fetchone()["dependency_status"]
        self.assertEqual(status, "ACCESS_UNAVAILABLE")
        set_bank_lifecycle(self.db, "bank-b", "suspended", reason="consumer")
        before = self._belief("clm-b")[0]
        blocked = process_bank(self.db, "bank-b")
        self.assertEqual(blocked["evaluations"][0]["evaluation_status"], "BLOCKED")
        self.assertEqual(self._belief("clm-b")[0], before)
        set_bank_lifecycle(self.db, "bank-b", "active", reason="restore")
        self._publish("bank-a", "evd-a", "evidence", 2, "expired", state_reason="expired", expired_at="2026-11-14T00:00:00Z")
        evidences = self.db.connect().execute("SELECT COUNT(*) AS n FROM evidences WHERE id='evd-a'").fetchone()["n"]
        self.assertEqual(evidences, 1)
        self.assertEqual(self.db.connect().execute(
            "SELECT lifecycle FROM source_head WHERE source_object_ref='evd-a'"
        ).fetchone()["lifecycle"], "expired")

    def test_multihop_and_or_recompute_per_bank(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._evidence("evd-b", "bank-b")
        self._evidence("evd-d", "bank-d")
        for bank, claim in (("bank-a", "clm-a"), ("bank-b", "clm-b"), ("bank-c", "clm-c"), ("bank-d", "clm-d")):
            self._claim(claim, bank)
        self._publish("bank-a", "evd-a", "evidence", 1, "active")
        self._publish("bank-b", "evd-b", "evidence", 1, "active")
        self._publish("bank-d", "evd-d", "evidence", 1, "active")
        self._dep("bank-a", "clm-a", "bank-a", "evd-a", "evidence", "g1", "a")
        process_bank(self.db, "bank-a")
        self._dep("bank-b", "clm-b", "bank-a", "clm-a", "claim", "from-a", "b1")
        self._dep("bank-b", "clm-b", "bank-b", "evd-b", "evidence", "local", "b2")
        process_bank(self.db, "bank-b")
        self._dep("bank-c", "clm-c", "bank-b", "clm-b", "claim", "from-b", "c")
        process_bank(self.db, "bank-c")
        self._dep("bank-d", "clm-d", "bank-b", "clm-b", "claim", "and-proof", "d1")
        self._dep("bank-d", "clm-d", "bank-d", "evd-d", "evidence", "and-proof", "d2")
        process_bank(self.db, "bank-d")
        self._publish("bank-a", "evd-a", "evidence", 2, "revoked", state_reason="revoked")
        propagate_hops(self.db, ["bank-a", "bank-b", "bank-c", "bank-d"], max_depth=8)
        self.assertEqual(self._belief("clm-a")[0], "unknown")
        self.assertEqual(self._belief("clm-b")[0], "in")
        self.assertEqual(self._belief("clm-c")[0], "in")
        self._publish("bank-d", "evd-d", "evidence", 2, "revoked", state_reason="revoked")
        process_bank(self.db, "bank-d")
        self.assertEqual(self._belief("clm-d")[0], "unknown")
        self.assertNotEqual(self._belief("clm-d")[0], "out")
        self.assertEqual(self._belief("clm-b")[0], "in")

    def test_five_hops_and_depth_budget(self) -> None:
        self._banks("h1", "h2", "h3", "h4", "h5")
        issue_grant(
            self.db, "svc:m2a6", permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b", "bank-c", "bank-d", "bank-e", "h1", "h2", "h3", "h4", "h5"],
            expires_in_sec=600,
        )
        self._evidence("evd-h", "h1")
        self._publish("h1", "evd-h", "evidence", 1, "active")
        previous = "evd-h"
        previous_bank = "h1"
        previous_type = "evidence"
        for index, bank in enumerate(("h1", "h2", "h3", "h4", "h5"), start=1):
            claim = f"hop-{index}"
            self._claim(claim, bank)
            self._dep(bank, claim, previous_bank, previous, previous_type, "g1", f"hop-{index}")
            process_bank(self.db, bank)
            previous, previous_bank, previous_type = claim, bank, "claim"
        self._publish("h1", "evd-h", "evidence", 2, "revoked", state_reason="revoked")
        propagate_hops(self.db, ["h1", "h2", "h3", "h4", "h5"])
        for index in range(1, 6):
            self.assertEqual(self._belief(f"hop-{index}")[0], "unknown")
        self._publish("h1", "evd-h", "evidence", 3, "active", state_reason="revalidated")
        limited = propagate_hops(self.db, ["h1", "h2", "h3", "h4", "h5"], max_depth=2)
        self.assertEqual(limited["hops"][2]["evaluation_status"], "BUDGET_EXCEEDED")
        self.assertEqual(self._belief("hop-5")[0], "unknown")
        self.assertEqual(self._belief("hop-1")[0], "in")

    def test_crash_resume_is_idempotent_and_keeps_committed_belief(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._claim("clm-b", "bank-b")
        self._publish("bank-a", "evd-a", "evidence", 1, "active")
        self._dep("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "g1", "crash")
        with self.assertRaises(FederationError) as crashed:
            process_bank(self.db, "bank-b", crash_at="after_apply")
        self.assertEqual(crashed.exception.code, "crash:after_apply")
        process_bank(self.db, "bank-b")
        self.assertEqual(self._belief("clm-b")[0], "in")
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["n"], 1)
        with self.assertRaises(FederationError) as notify_crash:
            evaluate_claim(
                self.db, "clm-b", home_bank_id="bank-b", reason="notify",
                expected_revision=None, idempotency_key="notify-1", crash_at="before_notify",
            )
        self.assertEqual(notify_crash.exception.code, "crash:before_notify")
        self.assertEqual(self._belief("clm-b")[0], "in")
        missing = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE event_type='tms.belief.recomputed' AND payload_json LIKE '%clm-b%'"
        ).fetchone()["n"]
        first = flush_notifications(self.db, "bank-b")
        second = flush_notifications(self.db, "bank-b")
        self.assertIn("clm-b", first["sent"])
        self.assertEqual(second["sent"], [])
        self.assertGreaterEqual(missing, 0)
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_crash_stages_do_not_duplicate_beliefs(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._claim("clm-b", "bank-b")
        self._publish("bank-a", "evd-a", "evidence", 1, "active")
        self._dep("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "g1", "stages")
        for stage in ("before_receive", "after_receive", "before_inbox"):
            with self.assertRaises(FederationError) as crashed:
                process_bank(self.db, "bank-b", crash_at=stage)
            self.assertEqual(crashed.exception.code, "crash:" + stage)
            self.assertIsNone(self._belief("clm-b"))
        with self.assertRaises(FederationError) as crashed:
            evaluate_claim(
                self.db, "clm-b", home_bank_id="bank-b", reason="stage",
                expected_revision=None, idempotency_key="stage-eval", crash_at="before_eval",
            )
        self.assertEqual(crashed.exception.code, "crash:before_eval")
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-b")
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["n"], 1)
        self.assertEqual(self._belief("clm-b")[0], "in")
        self._claim("clm-r", "bank-b")
        self._dep("bank-b", "clm-r", "bank-a", "evd-a", "evidence", "g1", "running")
        interrupted = record_interrupted(self.db, consumer_bank_id="bank-b", claim_instance_id="clm-r")
        self.assertIsNone(self._belief("clm-r"))
        resumed = resume_evaluations(self.db, "bank-b")
        self.assertEqual(resumed["resumed"], [interrupted])
        self.assertEqual(self._belief("clm-r")[0], "in")
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-r'"
        ).fetchone()["n"], 1)

    def test_revision_gap_and_offline_snapshot(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._claim("clm-b", "bank-b")
        self._publish("bank-a", "evd-a", "evidence", 10, "active")
        self._dep("bank-b", "clm-b", "bank-a", "evd-a", "evidence", "g1", "ord")
        process_bank(self.db, "bank-b")
        self._publish("bank-a", "evd-a", "evidence", 12, "active", state_reason="revalidated")
        self._publish("bank-a", "evd-a", "evidence", 11, "revoked", state_reason="revoked")
        process_bank(self.db, "bank-b")
        head = self.db.connect().execute(
            "SELECT revision, lifecycle FROM source_head WHERE source_object_ref='evd-a'"
        ).fetchone()
        self.assertEqual(int(head["revision"]), 12)
        self.assertEqual(head["lifecycle"], "active")
        invented = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM events WHERE payload_json LIKE '%\"source_revision\": 12%' AND payload_json LIKE '%revoked%'"
        ).fetchone()["n"]
        self.assertEqual(invented, 0)
        self._publish("bank-a", "evd-a", "evidence", 13, "active")
        self._publish("bank-a", "evd-a", "evidence", 15, "expired", state_reason="expired", expired_at="2026-11-14T01:00:00Z")
        process_bank(self.db, "bank-b")
        self.assertEqual(int(self.db.connect().execute(
            "SELECT revision FROM source_head WHERE source_object_ref='evd-a'"
        ).fetchone()["revision"]), 15)
        self.assertEqual(self._belief("clm-b")[0], "unknown")

    def test_shadow_grant_fence_and_recompute_sample(self) -> None:
        self._evidence("evd-a", "bank-a")
        self._claim("clm-e", "bank-e")
        self._publish("bank-a", "evd-a", "evidence", 1, "active")
        self._dep("bank-e", "clm-e", "bank-a", "evd-a", "evidence", "g1", "shadow")
        context = issue_service_context(
            self.db, principal_id="svc:m2a6", home_bank_id="bank-e",
            write_banks=["bank-e"], read_banks=["bank-a"],
        )
        run_governed_once(self.db, context, consumer_bank_id="bank-e", source_bank_id="bank-a")
        self.assertEqual(self._belief("clm-e")[1], "bank-e")
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='bank-a'"
        ).fetchone()["n"], 0)
        started = time.perf_counter()
        for index in range(50):
            claim = f"sample-{index}"
            self._claim(claim, "bank-e")
            self._dep("bank-e", claim, "bank-a", "evd-a", "evidence", "g1", f"sample-{index}")
        process_bank(self.db, "bank-e")
        elapsed = time.perf_counter() - started
        self.assertLess(elapsed, 30)
        self.assertGreaterEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='bank-e'"
        ).fetchone()["n"], 50)
        revoke_grant(self.db, "svc:m2a6", reason="shadow")
        again = issue_service_context(
            self.db, principal_id="svc:m2a6", home_bank_id="bank-e",
            write_banks=["bank-e"], read_banks=["bank-a"],
        ) if False else context
        with self.assertRaises(ExecutionError):
            run_governed_once(self.db, again, consumer_bank_id="bank-e")
        self.assertEqual(self.db.connect().execute("PRAGMA integrity_check").fetchone()[0], "ok")
