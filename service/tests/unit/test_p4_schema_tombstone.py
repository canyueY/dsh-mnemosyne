# -*- coding: utf-8 -*-
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.cognition.metacognition import analyze_impact
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType
from cognitive_memory.events.bus import EventBus
from cognitive_memory.evidence.derivation import DerivationStore
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.storage.db import Database
from cognitive_memory.tms.models import BeliefStatus


class SchemaTmsImpactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_analyze_impact_uses_tms(self) -> None:
        sid = self.svc.store_cognitive_schema(
            {
                "name": "风格",
                "type": "BEHAVIORAL",
                "state": "ACTIVE",
                "confidence": 0.5,
                "evidence": {"supporting": ["m1"], "counter": []},
                "relations": {"dependsOn": []},
                "network_links": [],
            }
        )
        child = self.svc.store_cognitive_schema(
            {
                "name": "子风格",
                "type": "BEHAVIORAL",
                "state": "VALIDATING",
                "confidence": 0.4,
                "evidence": {"supporting": [], "counter": []},
                "network_links": [{"relation": "SPLIT_FROM", "target_id": sid}],
            }
        )
        # parent points to child
        self.svc.update_cognitive_schema(
            sid,
            patch={
                "network_links": [{"relation": "SPLIT_INTO", "target_id": child}],
                "relations": {"specializes": [child]},
            },
        )
        pack = analyze_impact(self.svc, sid)
        self.assertTrue(pack.get("ok"))
        self.assertIn("seed_belief", pack)
        self.assertIn("tms_impact", pack)
        self.assertTrue(any(a.get("action") == "reevaluate" for a in pack.get("affected") or []))
        self.assertTrue(all(a.get("auto_overwrite") is False for a in pack.get("affected") or []))


class TombstoneCascadeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())
        self.claims = ClaimStore(self.db)
        self.estore = EvidenceObjectStore(self.db)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp.cleanup()

    def test_forget_cascades_claim_and_evidence(self) -> None:
        mem = self.svc.propose_memory(
            MemoryProposeIn(
                content="我喜欢夜航星",
                type=MemoryType.SEMANTIC,
                status=MemoryStatus.ACTIVE,
            )
        )
        prop = self.claims.propose_from_text(
            "我喜欢夜航星", source_memory_id=mem.id
        )
        cid = prop["claim_id"]
        self.claims.submit_verified(cid, evidence_refs=["obs_x"], actor="u")
        self.estore.from_legacy_memory_link(
            memory_id=mem.id, observation_id="obs_x", relation="supports"
        )
        out = self.svc.forget_memory(mem.id, hard=False)
        self.assertEqual(out.get("status"), MemoryStatus.INVALIDATED.value)
        cascade = out.get("cascade") or {}
        self.assertTrue(cascade.get("ok"))
        self.assertTrue(cascade.get("claims_superseded"))
        claim = self.claims.get(cid, follow_redirect=False)
        self.assertEqual(claim["lifecycle"], "superseded")
        self.assertEqual(claim["verification_status"], "unverified")
        # Belief persisted OUT even if another TmsStore instance ran cascade
        self.assertEqual(self.claims.tms.get_belief(cid).status, BeliefStatus.OUT)
        # claim row still exists (tombstone, not hard-deleted)
        self.assertIsNotNone(claim)

    def test_http_expansion_withdraws_revoked_source_but_retains_tombstone(self) -> None:
        mem = self.svc.propose_memory(MemoryProposeIn(
            content="U1 evidence fixture", status=MemoryStatus.ACTIVE
        ))
        ev = self.estore.create(
            source_type="legacy_memory_evidence", source_ref=mem.id,
            bank_id="personal", legacy_memory_id=mem.id, metadata={"audit_key": "keep"},
        )["evidence"]
        url = f"/api/v1/evidences/{ev['id']}"
        with TestClient(create_app(self.svc, access_token="u1-fixture")) as client:
            auth = {"Authorization": "Bearer u1-fixture"}
            self.assertEqual(client.get(url, headers=auth).status_code, 200)
            response = client.delete(f"/api/v1/memories/{mem.id}", headers=auth)
            self.assertEqual(response.status_code, 200, response.text)
            hidden = client.get(url, headers=auth)
            self.assertEqual(hidden.status_code, 404)
            self.assertEqual(hidden.json()["detail"]["message"], "resource_unavailable")
        audit = self.estore.get(ev["id"])
        self.assertEqual(audit["validation_state"], "revoked")
        self.assertEqual(audit["metadata"]["audit_key"], "keep")
        self.assertTrue(audit["metadata"]["tombstone"])
        store = DerivationStore(self.db)
        before = store.is_tombstoned(root_source_id=f"mem:{mem.id}")
        self.assertTrue(before["tombstoned"])
        self.assertEqual(before["actor"], "node:admin")
        store.record_tombstone(root_source_id=f"mem:{mem.id}", actor="later", reason="later")
        self.assertEqual(store.is_tombstoned(root_source_id=f"mem:{mem.id}"), before)

    def test_tombstone_failure_rolls_back_hard_and_soft_deletion(self) -> None:
        with self.db.transaction() as conn:
            conn.execute("""
                CREATE TRIGGER reject_tombstone
                BEFORE INSERT ON source_revision_tombstones
                BEGIN SELECT RAISE(ABORT, 'synthetic tombstone failure'); END
            """)
        for hard in (False, True):
            with self.subTest(hard=hard):
                text = "我喜欢春天" if hard else "我喜欢夜航星"
                mem = self.svc.propose_memory(MemoryProposeIn(
                    content=text, type=MemoryType.SEMANTIC, status=MemoryStatus.ACTIVE
                ))
                claim = self.claims.propose_from_text(text, source_memory_id=mem.id)["claim_id"]
                before = self.claims.get(claim, follow_redirect=False)
                before_memory = self.svc.get_memory(mem.id)
                with self.assertRaisesRegex(sqlite3.IntegrityError, "synthetic tombstone failure"):
                    self.svc.forget_memory(mem.id, hard=hard)
                self.assertEqual(self.svc.get_memory(mem.id), before_memory)
                self.assertEqual(self.claims.get(claim, follow_redirect=False), before)


if __name__ == "__main__":
    unittest.main()
