# -*- coding: utf-8 -*-
"""Dependency updates stay linear: a created event does not rewrite its siblings."""
from __future__ import annotations

import os
import tempfile
import unittest

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_federation import process_bank, publish_source, register_dependency
from cognitive_memory.identity import issue_grant, register_agent


class UpdateGranularityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        self.assertNotIn("mnemosyne memory bank", str(self.db.path).lower())
        self.updates = 0
        conn = self.db.connect()
        original = conn.execute

        def execute(sql, parameters=()):
            compact = " ".join(str(sql).split()).upper()
            if compact.startswith("UPDATE CROSS_BANK_DEPENDENCY") and "INVALIDATED_AT" in compact:
                self.updates += 1
            return original(sql, parameters)

        conn.execute = execute  # type: ignore[method-assign]
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as tx:
            for bank in ("src", "bank-b"):
                tx.execute(
                    "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES (?,?, '', '{}', ?, ?)",
                    (bank, bank, now, now),
                )
            tx.execute(
                """
                INSERT INTO evidences(
                  id, bank_id, source_type, source_ref, fingerprint, provenance_status,
                  independence_key, root_source_id, producer, role_hint, validation_state,
                  security_json, chain_json, metadata_json, created_at, updated_at
                ) VALUES ('evd','src','synthetic','','fp','partial','','','t','support',
                         'unverified','{}','[]','{}',?,?)
                """,
                (now, now),
            )
            for n in range(30):
                cid = f"clm-{n}"
                tx.execute(
                    """
                    INSERT INTO claims(
                      id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                      verification_status, scope_json, created_at, updated_at
                    ) VALUES (?, 'bank-b', 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                    """,
                    (cid, "h" + cid, now, now),
                )
        register_agent(self.db, agent_id="svc:opt", display_name="opt", metadata={"principal_type": "service"})
        issue_grant(
            self.db, "svc:opt", permissions=["memory.read", "memory.write"],
            banks=["src", "bank-b"], expires_in_sec=600,
        )
        publish_source(
            self.db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=1, lifecycle="active", belief="available", event_sequence=1,
        )

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_created_events_do_not_rewrite_siblings(self) -> None:
        self.updates = 0
        for n in range(30):
            register_dependency(
                self.db, agent_id="svc:opt", consumer_bank_id="bank-b", consumer_instance_id=f"clm-{n}",
                source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
                dependency_group_id="g1", idempotency_key=f"opt-{n}",
            )
        process_bank(self.db, "bank-b")
        self.assertEqual(self.updates, 0)
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'"
        ).fetchone()["n"], 0)
        self.updates = 0
        publish_source(
            self.db, source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            revision=2, lifecycle="revoked", belief="unknown", event_sequence=2, state_reason="revoked",
        )
        process_bank(self.db, "bank-b")
        self.assertEqual(self.updates, 30)
        unknowns = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='unknown' AND home_bank_id='bank-b'"
        ).fetchone()["n"]
        self.assertEqual(unknowns, 30)
        outs = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE status='out'"
        ).fetchone()["n"]
        self.assertEqual(outs, 0)

    def test_belief_events_are_not_applied_by_other_banks(self) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as tx:
            tx.execute(
                "INSERT INTO memory_banks(id, name, description, metadata_json, created_at, updated_at) VALUES ('bank-c','bank-c','','{}',?,?)",
                (now, now),
            )
        issue_grant(
            self.db, "svc:opt", permissions=["memory.read", "memory.write"],
            banks=["src", "bank-b", "bank-c"], expires_in_sec=600,
        )
        register_dependency(
            self.db, agent_id="svc:opt", consumer_bank_id="bank-b", consumer_instance_id="clm-0",
            source_bank_id="src", source_object_ref="evd", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="scope-0",
        )
        process_bank(self.db, "bank-b")
        process_bank(self.db, "bank-c")
        foreign = self.db.connect().execute(
            """
            SELECT COUNT(*) AS n FROM federation_inbox
            WHERE consumer_bank_id='bank-c' AND result NOT IN ('ignored', 'IGNORED', 'unscoped_belief')
            """
        ).fetchone()["n"]
        self.assertEqual(foreign, 0)
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='src'"
        ).fetchone()["n"], 0)
        scoped = self.db.connect().execute(
            "SELECT payload_json FROM events WHERE event_type='tms.belief.recomputed'"
        ).fetchall()
        self.assertTrue(scoped)
        self.assertTrue(all("bank-b" in row["payload_json"] for row in scoped))
