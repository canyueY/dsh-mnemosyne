# -*- coding: utf-8 -*-
"""The ownership census only reads. It must not create rows or tables."""

from __future__ import annotations

import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "cbcc_bank_ownership_audit.py"
_spec = importlib.util.spec_from_file_location("cbcc_bank_ownership_audit", _SCRIPT)
assert _spec and _spec.loader
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
audit = _mod.audit
connect_readonly = _mod.connect_readonly


def _seed(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE memory_banks (id TEXT PRIMARY KEY);
        INSERT INTO memory_banks(id) VALUES ('personal'), ('projects');
        CREATE TABLE claims (id TEXT PRIMARY KEY, bank_id TEXT, lifecycle TEXT);
        CREATE TABLE evidences (id TEXT PRIMARY KEY, bank_id TEXT, validation_state TEXT);
        CREATE TABLE claim_evidence (id TEXT PRIMARY KEY, claim_id TEXT, evidence_ref TEXT);
        CREATE TABLE tms_beliefs (node_id TEXT PRIMARY KEY, status TEXT);
        CREATE TABLE tms_justifications (
          id TEXT PRIMARY KEY, conclusion_id TEXT, premises_json TEXT
        );
        INSERT INTO claims VALUES ('c_personal', 'personal', 'verified'), ('c_proj', 'projects', 'proposed');
        INSERT INTO evidences VALUES ('e_personal', 'personal', 'valid'), ('e_proj', 'projects', 'valid');
        INSERT INTO claim_evidence VALUES ('l1', 'c_personal', 'e_personal'), ('l2', 'c_proj', 'e_personal');
        INSERT INTO tms_beliefs VALUES ('c_personal', 'in'), ('missing', 'out');
        INSERT INTO tms_justifications VALUES ('j1', 'c_proj', '["e_personal"]');
        """
    )
    conn.commit()
    conn.close()


class OwnershipAuditTests(unittest.TestCase):
    def test_census_does_not_write_and_separates_reference_from_ownership(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        path = Path(tmp.name) / "memory.db"
        try:
            _seed(path)
            before = path.stat().st_size
            conn = connect_readonly(path)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    conn.execute("INSERT INTO claims(id, bank_id, lifecycle) VALUES ('x','personal','proposed')")
                report = audit(conn)
            finally:
                conn.close()
            self.assertEqual(path.stat().st_size, before)
            classes = {row["kind"]: row["n"] for row in report["tms"]["node_classes"]}
            self.assertEqual(classes.get("unique_owner"), 3)
            self.assertEqual(classes.get("orphan"), 1)
            self.assertEqual(report["claim_evidence"]["cross_owner_reference"], 1)
            self.assertEqual(report["claim_evidence"]["same_owner"], 1)
            self.assertEqual(report["tms"]["justification_edges"]["cross_bank_edges"], 1)
            self.assertNotIn("id_collision_two_banks", classes)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
