# -*- coding: utf-8 -*-
"""M1-D runs on temporary databases. It does not open the production memory file."""

from __future__ import annotations

import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

import cognitive_memory.storage.migrations as migrations
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.storage.db import Database
from cognitive_memory.storage.m1d_schema import M1D_ID, M1DError, apply_m1d
from cognitive_memory.tms.authorize import TmsAuthzError
from cognitive_memory.tms.models import BeliefStatus
from tests.support import seed_evidence
from tests.unit.test_tms_propagate_authz import _agent, _claim


def _db_without_m1d(path: Path) -> Database:
    saved = list(migrations.MIGRATIONS)
    migrations.MIGRATIONS[:] = [item for item in saved if item[0] != M1D_ID]
    try:
        db = Database(path)
        db.ensure_schema()
    finally:
        migrations.MIGRATIONS[:] = saved
    return db


class M1DSchemaTests(unittest.TestCase):
    def test_backfill_keeps_knowledge_null_and_is_idempotent(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = _db_without_m1d(Path(tmp.name) / "memory.db")
        try:
            store = ClaimStore(db)
            seed_evidence(db, "ev_owned", bank="projects")
            claim = _claim(store, "桌上有一杯水", "projects")
            store.tms.persist_belief(claim, BeliefStatus.IN, ["seed"])
            store.tms.persist_belief("ev_owned", BeliefStatus.IN, ["seed"])
            now = "2026-11-13T00:00:00Z"
            with db.transaction() as conn:
                conn.execute(
                    """
                    INSERT INTO knowledge_nodes (id, kind, name, created_at, updated_at)
                    VALUES ('kn_unknown', 'fact', 'unscoped', ?, ?)
                    """,
                    (now, now),
                )
                conn.execute(
                    """
                    INSERT INTO tms_beliefs(node_id, status, reason_codes_json, updated_at)
                    VALUES ('kn_unknown', 'in', '[]', ?)
                    """,
                    (now,),
                )
                conn.execute(
                    """
                    INSERT INTO tms_justifications(
                      id, conclusion_id, premises_json, kind, valid, reason, actor,
                      policy_version, metadata_json, created_at, updated_at
                    ) VALUES ('j_claim', ?, '["ev_other_bank"]', 'support', 1, '', '', 'tms.v1', '{}', ?, ?)
                    """,
                    (claim, now, now),
                )
            before = _count(db, "tms_beliefs")
            with db.transaction() as conn:
                first = apply_m1d(conn)
            with db.transaction() as conn:
                second = apply_m1d(conn)
            self.assertEqual(first["beliefs_before"], before)
            self.assertEqual(first["beliefs_after"], before)
            self.assertEqual(second["backfill"]["beliefs_from_claims"], 0)
            with db.exclusive() as conn:
                claim_home = conn.execute(
                    "SELECT home_bank_id FROM tms_beliefs WHERE node_id=?",
                    (claim,),
                ).fetchone()["home_bank_id"]
                evidence_home = conn.execute(
                    "SELECT home_bank_id FROM tms_beliefs WHERE node_id='ev_owned'"
                ).fetchone()["home_bank_id"]
                knowledge_home = conn.execute(
                    "SELECT home_bank_id FROM tms_beliefs WHERE node_id='kn_unknown'"
                ).fetchone()["home_bank_id"]
                just_home = conn.execute(
                    "SELECT home_bank_id FROM tms_justifications WHERE id='j_claim'"
                ).fetchone()["home_bank_id"]
                pk = [row[1] for row in conn.execute("PRAGMA table_info(tms_beliefs)") if row[5]]
            self.assertEqual(claim_home, "projects")
            self.assertEqual(evidence_home, "projects")
            self.assertIsNone(knowledge_home)
            self.assertEqual(just_home, "projects")
            self.assertEqual(pk, ["node_id"])
            self.assertEqual(_count(db, "tms_beliefs"), before)
        finally:
            db.close()
            tmp.cleanup()

    def test_interrupt_rolls_back_and_rerun_succeeds(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = _db_without_m1d(Path(tmp.name) / "memory.db")
        try:
            with self.assertRaises(RuntimeError):
                with db.transaction() as conn:
                    apply_m1d(conn)
                    raise RuntimeError("interrupt")
            with db.exclusive() as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info(tms_beliefs)")}
            self.assertNotIn("home_bank_id", columns)
            with db.transaction() as conn:
                apply_m1d(conn)
            with db.exclusive() as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info(tms_beliefs)")}
                readable = conn.execute("SELECT node_id, status FROM tms_beliefs").fetchall()
            self.assertIn("home_bank_id", columns)
            self.assertEqual(list(readable), [])
        finally:
            db.close()
            tmp.cleanup()

    def test_cross_bank_overwrite_is_rejected(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(tmp.name) / "memory.db")
        try:
            store = ClaimStore(db)
            claim = _claim(store, "桌上有一杯水", "alpha")
            store.tms.persist_belief(claim, BeliefStatus.IN, ["seed"])
            with db.transaction() as conn:
                conn.execute("UPDATE claims SET bank_id='beta' WHERE id=?", (claim,))
            with self.assertRaises(TmsAuthzError) as caught:
                store.tms.persist_belief(claim, BeliefStatus.OUT, ["other-bank"])
            self.assertEqual(caught.exception.code, "belief_home_conflict")
            with db.exclusive() as conn:
                row = conn.execute(
                    "SELECT status, home_bank_id FROM tms_beliefs WHERE node_id=?",
                    (claim,),
                ).fetchone()
            self.assertEqual(row["status"], "in")
            self.assertEqual(row["home_bank_id"], "alpha")
        finally:
            db.close()
            tmp.cleanup()

    def test_timestamp_replay_is_rejected_and_bumps_are_not_lost(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        db = Database(Path(tmp.name) / "memory.db")
        try:
            store = ClaimStore(db)
            seed_evidence(db, "ev_alpha", bank="alpha")
            alpha = _claim(store, "我喜欢夜航星", "alpha")
            store.submit_verified(alpha, evidence_refs=["ev_alpha"], actor="u")
            access, grant = _agent(db, ["alpha"])
            with self.assertRaises(TmsAuthzError) as caught:
                store.tms.propagate_for_access(
                    access,
                    [alpha],
                    home_bank_id="alpha",
                    authz_revision=grant["updated_at"],
                )
            self.assertEqual(caught.exception.code, "authz_stale")
            with db.transaction() as conn:
                conn.execute("UPDATE agent_grants SET revision=0 WHERE id=?", (grant["id"],))
            with self.assertRaises(TmsAuthzError) as caught:
                store.tms.propagate_for_access(access, [alpha], home_bank_id="alpha")
            self.assertEqual(caught.exception.code, "authz_revision_invalid")
            with db.transaction() as conn:
                conn.execute("UPDATE agent_grants SET revision=1 WHERE id=?", (grant["id"],))
            start = threading.Barrier(8)
            def bump() -> None:
                start.wait()
                with db.transaction() as conn:
                    conn.execute(
                        "UPDATE agent_grants SET revision=revision+1 WHERE id=?",
                        (grant["id"],),
                    )
            threads = [threading.Thread(target=bump) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            with db.exclusive() as conn:
                revision = conn.execute(
                    "SELECT revision FROM agent_grants WHERE id=?",
                    (grant["id"],),
                ).fetchone()["revision"]
            self.assertEqual(int(revision), 9)
            with self.assertRaises(TmsAuthzError) as caught:
                store.tms.propagate_for_access(
                    access, [alpha], home_bank_id="alpha", authz_revision="1"
                )
            self.assertEqual(caught.exception.code, "authz_stale")
        finally:
            db.close()
            tmp.cleanup()

    def test_apply_without_required_tables_stops(self) -> None:
        conn = sqlite3.connect(":memory:")
        try:
            with self.assertRaises(M1DError):
                apply_m1d(conn)
        finally:
            conn.close()


def _count(db: Database, table: str) -> int:
    with db.exclusive() as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
