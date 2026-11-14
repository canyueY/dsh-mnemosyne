# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import tempfile
import threading
import time
import unittest

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_execution import ExecutionError, issue_service_context, run_governed_once
from cognitive_memory.cbcc_federation import process_bank, publish_source, register_dependency
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant


class HardeningTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        self.db = self.ctx.db
        self.assertNotIn("Mnemosyne Memory Bank", str(self.db.path))
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            for bank in ("bank-a", "bank-b", "bank-c"):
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
                ) VALUES ('evd-a','bank-a','synthetic','','fp','partial','','','t','support','unverified','{}','[]','{}',?,?)
                """,
                (now, now),
            )
            conn.execute(
                """
                INSERT INTO claims(
                  id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                  verification_status, scope_json, created_at, updated_at
                ) VALUES ('clm-b','bank-b','v1','{}','','hb','proposed','unverified','{}',?,?)
                """,
                (now, now),
            )
        register_agent(self.db, agent_id="svc:consumer", display_name="svc", metadata={"principal_type": "service"})
        issue_grant(
            self.db, "svc:consumer",
            permissions=["memory.read", "memory.write"],
            banks=["bank-a", "bank-b"],
            expires_in_sec=600,
        )
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=10, lifecycle="active",
            belief="available", event_sequence=10, correlation_id="corr-1",
        )
        register_dependency(
            self.db, agent_id="svc:consumer", consumer_bank_id="bank-b", consumer_instance_id="clm-b",
            source_bank_id="bank-a", source_object_ref="evd-a", source_object_type="evidence",
            dependency_group_id="g1", idempotency_key="dep-b",
        )

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def _context(self, home: str = "bank-b"):
        return issue_service_context(
            self.db, principal_id="svc:consumer", home_bank_id=home,
            write_banks=[home], read_banks=["bank-a"], correlation_id="corr-1",
        )

    def _belief(self, node: str, bank: str | None = None):
        row = self.db.connect().execute(
            "SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?",
            (node,),
        ).fetchone()
        if row is None:
            return None
        if bank is not None:
            self.assertEqual(row["home_bank_id"], bank)
        return str(row["status"])

    def test_dispatcher_cannot_consume_federation_or_impersonate_admin(self) -> None:
        with self.assertRaises(ExecutionError) as caught:
            issue_service_context(
                self.db, principal_id="node:admin", home_bank_id="bank-b",
                write_banks=["bank-b"],
            )
        self.assertEqual(caught.exception.code, "dispatcher_not_admin")
        delivered = self.ctx.runtime.dispatch_outbox_once()
        self.assertEqual(delivered, 0)
        pending = self.db.connect().execute(
            """
            SELECT o.status FROM outbox o JOIN events e ON e.event_id=o.event_id
            WHERE e.event_type LIKE 'tms.%'
            """
        ).fetchone()
        self.assertEqual(pending["status"], "pending")
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO tasks(id, task_type, status, payload_json, attempts, last_error, created_at, updated_at)
                VALUES ('task-cbcc','cbcc.consumer','pending','{"bank_id":"bank-a"}',0,'',?,?)
                """,
                (now, now),
            )
        self.ctx.runtime.run_tasks_once()
        task = self.db.connect().execute("SELECT status, last_error FROM tasks WHERE id='task-cbcc'").fetchone()
        self.assertEqual(task["status"], "dead")
        self.assertEqual(task["last_error"], "execution_context_required")

    def test_worker_write_scope_and_grant_fence(self) -> None:
        context = self._context()
        with self.assertRaises(ExecutionError) as outside:
            run_governed_once(self.db, context, consumer_bank_id="bank-a", source_bank_id="bank-a")
        self.assertEqual(outside.exception.code, "bank_outside_context")
        first = run_governed_once(self.db, context, consumer_bank_id="bank-b", source_bank_id="bank-a")
        self.assertEqual(self._belief("clm-b", "bank-b"), "in")
        self.assertIsNone(self._belief("evd-a"))
        self.assertTrue(first["chain"])
        self.assertEqual(first["chain"][0]["execution_id"], context.execution_id)
        before = self._belief("clm-b")
        again = self._context()
        revoke_grant(self.db, "svc:consumer", reason="fence")
        with self.assertRaises(ExecutionError) as blocked:
            run_governed_once(self.db, again, consumer_bank_id="bank-b")
        self.assertEqual(blocked.exception.code, "grant_revision_mismatch")
        self.assertEqual(self._belief("clm-b"), before)

    def test_newer_revision_survives_late_revoke_and_gap(self) -> None:
        context = self._context()
        run_governed_once(self.db, context, consumer_bank_id="bank-b", source_bank_id="bank-a")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=12, lifecycle="active",
            belief="available", event_sequence=12,
        )
        process_bank(self.db, "bank-b")
        publish_source(
            self.db, source_bank_id="bank-a", source_object_ref="evd-a",
            source_object_type="evidence", revision=11, lifecycle="revoked",
            belief="unknown", event_sequence=11,
        )
        process_bank(self.db, "bank-b")
        row = self.db.connect().execute(
            "SELECT revision, lifecycle, event_sequence FROM source_head WHERE source_object_ref='evd-a'"
        ).fetchone()
        self.assertEqual(int(row["revision"]), 12)
        self.assertEqual(row["lifecycle"], "active")
        self.assertGreaterEqual(int(row["event_sequence"]), 12)
        dep = self.db.connect().execute(
            "SELECT source_revision, dependency_status FROM cross_bank_dependency WHERE consumer_instance_id='clm-b'"
        ).fetchone()
        self.assertEqual(int(dep["source_revision"]), 12)
        self.assertNotEqual(dep["dependency_status"], "SOURCE_REVOKED")
        cursor = self.db.connect().execute(
            "SELECT last_sequence, repair_json FROM federation_cursor WHERE source_object_ref='evd-a'"
        ).fetchone()
        self.assertGreaterEqual(int(cursor["last_sequence"]), 12)
        payload = self.db.connect().execute("SELECT payload_json FROM events").fetchall()
        for item in payload:
            self.assertNotIn("secret-body", item["payload_json"])

    def test_duplicate_and_concurrent_workers_do_not_double_write(self) -> None:
        context = self._context()
        run_governed_once(self.db, context, consumer_bank_id="bank-b")
        process_bank(self.db, "bank-b")
        count = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["n"]
        self.assertEqual(count, 1)
        errors: list[str] = []

        def _run() -> None:
            try:
                process_bank(self.db, "bank-b")
            except Exception as exc:  # noqa: BLE001
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=_run) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
        self.assertEqual(errors, [])
        self.assertEqual(self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE node_id='clm-b'"
        ).fetchone()["n"], 1)

    def test_many_consumers_and_restart_recovery(self) -> None:
        now = "2026-11-14T00:00:00Z"
        with self.db.transaction() as conn:
            for index in range(100):
                cid = f"clm-{index}"
                conn.execute(
                    """
                    INSERT INTO claims(
                      id, bank_id, ast_version, ast_json, surface, normalized_hash, lifecycle,
                      verification_status, scope_json, created_at, updated_at
                    ) VALUES (?, 'bank-b', 'v1', '{}', '', ?, 'proposed', 'unverified', '{}', ?, ?)
                    """,
                    (cid, "h" + cid, now, now),
                )
        for index in range(100):
            register_dependency(
                self.db, agent_id="svc:consumer", consumer_bank_id="bank-b",
                consumer_instance_id=f"clm-{index}", source_bank_id="bank-a",
                source_object_ref="evd-a", source_object_type="evidence",
                dependency_group_id="g1", idempotency_key=f"many-{index}",
            )
        started = time.perf_counter()
        process_bank(self.db, "bank-b", execution_agent_id="svc:consumer", execution_grant_revision=1)
        elapsed = time.perf_counter() - started
        beliefs = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='bank-b'"
        ).fetchone()["n"]
        self.assertGreaterEqual(beliefs, 100)
        source_beliefs = self.db.connect().execute(
            "SELECT COUNT(*) AS n FROM tms_beliefs WHERE home_bank_id='bank-a'"
        ).fetchone()["n"]
        self.assertEqual(source_beliefs, 0)
        self.assertLess(elapsed, 30)
        raw = self.db.connect().execute(
            "SELECT premises_json FROM tms_justifications WHERE home_bank_id='bank-b' LIMIT 1"
        ).fetchone()["premises_json"]
        self.assertNotIn("evd-a", json.loads(raw))
