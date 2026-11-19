# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

for key in list(os.environ):
    if key.startswith("DSH_MEMORY"):
        os.environ.pop(key, None)

from cognitive_memory.bootstrap import build_context
from cognitive_memory.cbcc_governance import disable_owner
from cognitive_memory.cbcc_lifecycle_coverage import ENTRY_COVERAGE
from cognitive_memory.identity import issue_grant, register_agent, revoke_grant
from cognitive_memory.identity.grants import AgentAccessError, _reject_if_access_blocked

SERVICE = Path(__file__).resolve().parents[2]
PY = sys.executable


class LifecycleClosureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.ctx = build_context(data_dir=self.tmp.name, token="node-token")
        register_agent(self.ctx.db, agent_id="agent:mcp-owner", display_name="mcp")
        register_agent(self.ctx.db, agent_id="agent:other-owner", display_name="other")
        self.token = issue_grant(
            self.ctx.db, "agent:mcp-owner", permissions=["memory.read", "memory.write"], banks=["personal"], expires_in_sec=600,
        )["agent_token"]
        self.other = issue_grant(
            self.ctx.db, "agent:other-owner", permissions=["memory.read"], banks=["personal"], expires_in_sec=600,
        )["agent_token"]
        self.ctx.db.close()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _mcp(self, token: str, agent: str = "agent:mcp-owner", tool: str = "memory_health", arguments: dict | None = None) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env["CBCC_DATA_DIR"] = self.tmp.name
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            [PY, "-c",
             "import os\n"
             "from cognitive_memory.bootstrap import build_context\n"
             "from cognitive_memory.mcp.server import run_mcp_stdio\n"
             "ctx = build_context(data_dir=os.environ['CBCC_DATA_DIR'], token='node-token')\n"
             "run_mcp_stdio(ctx.service)\n"],
            cwd=str(SERVICE), env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        )
        args = {"agent_id": agent, "agent_token": token}
        args.update(arguments or {})
        payload = "\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
                "name": tool,
                "arguments": args,
            }}),
        ]) + "\n"
        out, err = proc.communicate(payload, timeout=30)
        return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)

    def test_mcp_process_rejects_disabled_owner_and_keeps_other(self) -> None:
        alive = self._mcp(self.token)
        self.assertIn('"result"', alive.stdout)
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        disable_owner(ctx.db, "agent:mcp-owner")
        ctx.db.close()
        dead = self._mcp(self.token)
        self.assertIn("access_blocked", dead.stdout)
        other = self._mcp(self.other, "agent:other-owner")
        self.assertIn('"result"', other.stdout)

    def test_mcp_process_covers_grant_bank_and_restart(self) -> None:
        missing = self._mcp("", "")
        self.assertIn("no_grant", missing.stdout)
        foreign = self._mcp(self.token, arguments={"bank_id": "projects"})
        self.assertIn("bank_denied", foreign.stdout)
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        before = ctx.db.connect().execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        revoke_grant(ctx.db, "agent:mcp-owner", reason="mcp-test")
        ctx.db.close()
        revoked = self._mcp(self.token, tool="memory_observe", arguments={"content": "nope", "confirm": True})
        self.assertIn("revoked", revoked.stdout)
        restarted = self._mcp(self.token)
        self.assertIn("revoked", restarted.stdout)
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        after = ctx.db.connect().execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        self.assertEqual(before, after)
        register_agent(ctx.db, agent_id="node:admin-b", display_name="admin-b")
        disable_owner(ctx.db, "agent:mcp-owner")
        _reject_if_access_blocked(ctx.db, "node:admin-b")
        ctx.db.close()

    def test_ungoverned_entries_stay_blocked(self) -> None:
        self.assertEqual(ENTRY_COVERAGE["dispatcher"], "BLOCKED")
        self.assertEqual(ENTRY_COVERAGE["dispatcher_federation"], "GATED")
        self.assertEqual(ENTRY_COVERAGE["background_tasks"], "BLOCKED")
        self.assertEqual(ENTRY_COVERAGE["cbcc_tasks"], "GATED")
        self.assertEqual(ENTRY_COVERAGE["raw_sql"], "BLOCKED")

    def test_cli_process_and_node_admin(self) -> None:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(SERVICE / "src")
        env["CBCC_DATA_DIR"] = self.tmp.name
        env["CBCC_AGENT_ID"] = "agent:mcp-owner"
        env["CBCC_AGENT_TOKEN"] = self.token
        allowed = subprocess.run([PY, str(SERVICE / "scripts" / "cbcc_guarded_call.py")], env=env, cwd=str(SERVICE), capture_output=True, text=True)
        self.assertEqual(allowed.stdout.strip(), "allow")
        ctx = build_context(data_dir=self.tmp.name, token="node-token")
        disable_owner(ctx.db, "agent:mcp-owner")
        register_agent(ctx.db, agent_id="node:admin", display_name="node")
        disable_owner(ctx.db, "node:admin")
        with self.assertRaises(AgentAccessError):
            _reject_if_access_blocked(ctx.db, "node:admin")
        ctx.db.close()
        denied = subprocess.run([PY, str(SERVICE / "scripts" / "cbcc_guarded_call.py")], env=env, cwd=str(SERVICE), capture_output=True, text=True)
        self.assertEqual(denied.returncode, 2)
        self.assertEqual(denied.stdout.strip(), "access_blocked")
        enterprise = subprocess.run([PY, str(SERVICE / "scripts" / "cbcc_enterprise_custody.py")], capture_output=True, text=True)
        self.assertEqual(enterprise.returncode, 2)
        self.assertEqual(json.loads(enterprise.stdout)["enterprise_dual_account"], "BLOCKED")
