# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

for _key in list(os.environ):
    if _key.startswith("DSH_MEMORY"):
        os.environ.pop(_key, None)
os.environ["CBCC_S2_CRED_PREFIX"] = f"CBCC-S2-Lab-gov-{os.getpid()}"

from cognitive_memory.bootstrap import build_context
from cognitive_memory.bootstrap_bank import BootstrapError
from cognitive_memory.cbcc_governance import (
    append_ledger,
    default_policy,
    disable_owner,
    evaluate_trust_operation,
    merge_policy,
    recovery_decision,
    request_downgrade,
    verify_policy_document,
    verify_v2,
)
from cognitive_memory.cbcc_trust import enroll_anchor, sign_with_anchor
from cognitive_memory.identity import AgentAccessError, authenticate_agent, issue_grant, register_agent, require_agent_access
from cognitive_memory.identity.grant_cache import DEFAULT_GRANT_CACHE
from cognitive_memory.storage.write_profile import REQUIRED_CAPABILITIES, WHITELIST_VERSION

SERVICE = Path(__file__).resolve().parents[2]
PY = sys.executable


def _window() -> tuple[str, str]:
    now = datetime.now(timezone.utc)
    return ((now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))


def _body(mode: str, *, issuer: str, role: str, key_id: str, purpose: str, revision: int = 1) -> dict:
    start, end = _window()
    return {
        "schema_version": 2,
        "kind": "governance_signature",
        "governance_mode": mode,
        "policy_revision": revision,
        "issuer_principal_id": issuer,
        "issuer_role": role,
        "key_id": key_id,
        "key_purpose": purpose,
        "approval_id": "cappr_gov",
        "permit_id": "cpermit_gov",
        "target_bank_id": "cbcc-s2-isolation-20261114T090000Z",
        "owner_principal_id": "agent:cbcc-gov-owner",
        "manifest_hash": "abc",
        "database_identity": {"volume": 1, "file_index": 2},
        "database_fingerprint": "finger",
        "expected_changes": {"memory_banks": 1, "evidences": 1, "agent_grants": 0},
        "valid_from": start,
        "expires_at": end,
        "operation_scope": "cbcc_s2_test_bank_bootstrap",
        "target_environment": "disposable",
    }


class GovernanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.root = Path(self.tmp.name)
        os.environ["CBCC_S2_RECOVERY_LEDGER"] = str(self.root / "recovery.jsonl")
        self.registry = self.root / "registry.json"
        start, end = _window()
        self.approval_key = enroll_anchor(
            self.registry, purpose="operation_approval", scope="disposable",
            valid_from=start, valid_until=end,
            issuer_role="operation_approver",
        )["anchor_id"]
        self.permit_key = enroll_anchor(
            self.registry, purpose="execution_permit", scope="disposable",
            valid_from=start, valid_until=end,
            issuer_role="permit_issuer",
        )["anchor_id"]

    def tearDown(self) -> None:
        from cognitive_memory.cbcc_trust import _cred_delete
        for anchor in (self.approval_key, self.permit_key):
            _cred_delete("key", anchor)
        self.tmp.cleanup()

    def _sign(self, anchor: str, purpose: str, body: dict) -> dict:
        runner = self.root / f"sign-{purpose}.py"
        runner.write_text(
            "import json,sys\n"
            "from pathlib import Path\n"
            "from cognitive_memory.cbcc_trust import sign_with_anchor\n"
            "reg, anchor, purpose, src, out = sys.argv[1:]\n"
            "body = json.loads(Path(src).read_text(encoding='utf-8'))\n"
            "Path(out).write_text(json.dumps(sign_with_anchor(Path(reg), anchor, body, purpose=purpose)), encoding='utf-8')\n",
            encoding="utf-8",
        )
        src = self.root / f"in-{purpose}.json"
        out = self.root / f"out-{purpose}.json"
        src.write_text(json.dumps(body), encoding="utf-8")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        completed = subprocess.run(
            [PY, str(runner), str(self.registry), anchor, purpose, str(src), str(out)],
            env=env, cwd=str(SERVICE), capture_output=True, text=True,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(out.read_text(encoding="utf-8"))

    def _verified(self, document: dict) -> dict:
        return verify_v2(document, self.registry)

    def test_personal_same_person_two_keys_allowed(self) -> None:
        approval = self._verified(self._sign(self.approval_key, "operation_approval", _body("personal", issuer="person:dev", role="operation_approver", key_id=self.approval_key, purpose="operation_approval")))
        permit = self._verified(self._sign(self.permit_key, "execution_permit", _body("personal", issuer="person:dev", role="permit_issuer", key_id=self.permit_key, purpose="execution_permit")))
        decision = evaluate_trust_operation(policy=default_policy("personal"), approvals=[approval], permit=permit)
        self.assertEqual(decision["decision"], "ALLOW")
        self.assertEqual(decision["reason"], "personal_distinct_keys")

    def test_same_key_and_enterprise_identity_failures(self) -> None:
        approval = self._verified(self._sign(self.approval_key, "operation_approval", _body("enterprise", issuer="person:one", role="operation_approver", key_id=self.approval_key, purpose="operation_approval")))
        permit = dict(approval)
        permit["key_purpose"] = "execution_permit"
        permit["key_id"] = approval["key_id"]
        decision = evaluate_trust_operation(policy=default_policy("enterprise"), approvals=[approval], permit=permit)
        self.assertEqual(decision["reason"], "key_reused")
        permit = self._verified(self._sign(self.permit_key, "execution_permit", _body("enterprise", issuer="person:one", role="permit_issuer", key_id=self.permit_key, purpose="execution_permit")))
        decision = evaluate_trust_operation(policy=default_policy("enterprise"), approvals=[approval], permit=permit)
        self.assertEqual(decision["reason"], "enterprise_same_principal")
        permit = self._verified(self._sign(self.permit_key, "execution_permit", _body("enterprise", issuer="person:two", role="permit_issuer", key_id=self.permit_key, purpose="execution_permit")))
        other = dict(approval)
        other["issuer_principal_id"] = "person:three"
        decision = evaluate_trust_operation(policy=default_policy("enterprise"), approvals=[approval, other], permit=permit)
        self.assertEqual(decision, {"decision": "BLOCKED", "reason": "custody_unproven"})

    def test_team_threshold_and_duplicate_principal(self) -> None:
        policy = default_policy("team")
        policy["approval"]["threshold"] = 2
        policy["approval"]["require_independent_signer"] = True
        one = self._verified(self._sign(self.approval_key, "operation_approval", _body("team", issuer="person:a", role="operation_approver", key_id=self.approval_key, purpose="operation_approval")))
        permit = self._verified(self._sign(self.permit_key, "execution_permit", _body("team", issuer="person:c", role="permit_issuer", key_id=self.permit_key, purpose="execution_permit")))
        self.assertEqual(evaluate_trust_operation(policy=policy, approvals=[one], permit=permit)["reason"], "threshold_not_met")
        second = dict(one)
        second["issuer_principal_id"] = "person:b"
        self.assertEqual(evaluate_trust_operation(policy=policy, approvals=[one, second], permit=permit)["decision"], "ALLOW")
        self.assertEqual(evaluate_trust_operation(policy=policy, approvals=[one, dict(one)], permit=permit)["reason"], "threshold_not_met")

    def test_policy_signature_floor_and_downgrade(self) -> None:
        with self.assertRaises(BootstrapError) as caught:
            verify_policy_document({"approval_governance_mode": "personal"}, self.registry)
        self.assertEqual(caught.exception.code, "policy_unsigned")
        weak = default_policy("team")
        weak["permit"]["single_use"] = False
        with self.assertRaises(BootstrapError) as caught:
            merge_policy(default_policy("team"), weak)
        self.assertEqual(caught.exception.code, "governance_floor_rejected")
        with self.assertRaises(BootstrapError):
            request_downgrade(default_policy("enterprise"), default_policy("personal"), open_permits=[], approver_role="operation_approver")
        with self.assertRaises(BootstrapError):
            request_downgrade(default_policy("enterprise"), default_policy("personal"), open_permits=[{"state": "RESERVED"}], approver_role="governance_admin")
        lowered = request_downgrade(default_policy("enterprise"), default_policy("personal"), open_permits=[], approver_role="governance_admin")
        self.assertEqual(lowered["policy_revision"], 2)
        self.assertTrue(lowered["permit"]["single_use"])

    def test_recovery_domains(self) -> None:
        self.assertEqual(recovery_decision("cpermit-clear", sqlite_consumed=False)["decision"], "ALLOW")
        append_ledger({"permit_id": "cpermit-l4", "state": "COMMITTED", "ledger_revision": 1})
        level4 = recovery_decision("cpermit-l4", sqlite_consumed=False)
        self.assertEqual(level4["decision"], "DENY")
        self.assertEqual(level4["reason"], "permit_consumed")
        append_ledger({"permit_id": "cpermit-open", "state": "EXECUTING", "ledger_revision": 2})
        disagreement = recovery_decision("cpermit-open", sqlite_consumed=True)
        self.assertEqual(disagreement["decision"], "RECONCILE_REQUIRED")
        append_ledger({"permit_id": "cpermit-mid", "state": "EXECUTING", "ledger_revision": 1})
        self.assertEqual(recovery_decision("cpermit-mid", sqlite_consumed=False)["decision"], "RECONCILE_REQUIRED")

    def test_owner_disable_blocks_token_immediately(self) -> None:
        data = build_context(data_dir=self.tmp.name, token="node-token")
        register_agent(data.db, agent_id="agent:gov-owner", display_name="gov")
        issued = issue_grant(data.db, "agent:gov-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=600)
        token = issued["agent_token"]
        authenticate_agent(data.db, "agent:gov-owner", token)
        DEFAULT_GRANT_CACHE.put("agent:gov-owner", {"id": "stale", "revision": 0})
        disabled = disable_owner(data.db, "agent:gov-owner")
        self.assertEqual(disabled["governance_lifecycle"], "DISABLED")
        with self.assertRaises(AgentAccessError) as caught:
            authenticate_agent(data.db, "agent:gov-owner", token)
        self.assertEqual(caught.exception.code, "access_blocked")
        with self.assertRaises(AgentAccessError) as caught:
            issue_grant(data.db, "agent:gov-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=60)
        self.assertEqual(caught.exception.code, "access_blocked")
        with self.assertRaises(AgentAccessError) as caught:
            require_agent_access(data.db, "agent:gov-owner", token, permission="memory.read", bank="personal", resource="evidences.get")
        self.assertEqual(caught.exception.code, "access_blocked")
        conn_holder = data.db
        row = None
        with conn_holder.exclusive() as conn:
            row = conn.execute("SELECT metadata_json FROM identity_principals WHERE id='agent:gov-owner'").fetchone()
            active = conn.execute("SELECT COUNT(*) FROM agent_grants WHERE agent_id='agent:gov-owner' AND revoked_at IS NULL").fetchone()[0]
            audit = conn.execute("SELECT COUNT(*) FROM agent_audit WHERE agent_id='agent:gov-owner' AND action='owner_disable'").fetchone()[0]
        self.assertEqual(active, 0)
        self.assertEqual(audit, 1)
        self.assertEqual(json.loads(row[0])["governance_lifecycle"], "DISABLED")
        data.db.close()
        self.assertEqual(WHITELIST_VERSION, 1)
        self.assertEqual(len(REQUIRED_CAPABILITIES), 4)

    def test_disable_races_grant_issue(self) -> None:
        data = build_context(data_dir=str(self.root / "race"), token="node-token")
        register_agent(data.db, agent_id="agent:race-owner", display_name="race")
        errors: list[str] = []

        def _issue() -> None:
            try:
                issue_grant(data.db, "agent:race-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=60)
            except AgentAccessError as exc:
                errors.append(exc.code)

        def _stop() -> None:
            try:
                disable_owner(data.db, "agent:race-owner")
            except BootstrapError as exc:
                errors.append(exc.code)

        threads = [threading.Thread(target=_issue), threading.Thread(target=_stop)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        with data.db.exclusive() as conn:
            active = conn.execute("SELECT COUNT(*) FROM agent_grants WHERE agent_id='agent:race-owner' AND revoked_at IS NULL").fetchone()[0]
            state = json.loads(conn.execute("SELECT metadata_json FROM identity_principals WHERE id='agent:race-owner'").fetchone()[0])
        data.db.close()
        self.assertEqual(state.get("governance_lifecycle"), "DISABLED")
        self.assertEqual(active, 0)
        self.assertTrue(set(errors) <= {"access_blocked", "database_locked", "bootstrap_failed"} or not errors)
