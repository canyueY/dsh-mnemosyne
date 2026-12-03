# -*- coding: utf-8 -*-
"""Isolated HTTP node for TypeScript, DSH tool execution, the pet, and Workspace."""
import json
import os
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import uvicorn

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryStatus, MemoryType
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.storage.db import Database


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = int(sock.getsockname()[1])
    sock.close()
    return port


class IsolatedHostChainTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory.db")
        self.svc = MemoryService(self.db, EventBus())
        register_agent(self.db, agent_id="agent:host", display_name="host")
        self.agent_token = issue_grant(
            self.db, "agent:host", permissions=["memory.read"], banks=["personal"]
        )["agent_token"]
        store = ScenarioStore(self.db)
        scenario = store.create_scenario(name="host", owner="agent:host", status="active")["scenario"]["id"]
        self.task_id = store.create_task_context(
            principal="agent:host", scenario_id=scenario, allowed_banks=["personal"]
        )["task_context"]["id"]
        for content in ("宿主记录 铁锅和砧板", "宿主记录 汽车轮胎"):
            memory_id = self.svc.propose_memory(
                MemoryProposeIn(content=content, type=MemoryType.SEMANTIC, status=MemoryStatus.ACTIVE)
            ).id
            store.add_membership(scenario, memory_id, object_kind="Memory", status="confirmed")
        self.port = _free_port()
        self.server = uvicorn.Server(
            uvicorn.Config(create_app(self.svc, access_token="node-token"), host="127.0.0.1", port=self.port, log_level="error")
        )
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            self.thread.join(0.05)
        self.assertTrue(self.server.started)
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self) -> None:
        self.server.should_exit = True
        self.thread.join(2)
        self.db.close()
        self.tmp.cleanup()

    def _probe_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["K1_BASE_URL"] = self.base
        env["K1_TOKEN"] = "node-token"
        env["K1_AGENT"] = "agent:host"
        env["K1_AGENT_TOKEN"] = self.agent_token
        env["K1_TASK"] = self.task_id
        env["PYTHONIOENCODING"] = "utf-8"
        return env

    def test_typescript_and_dsh_hit_the_same_node(self) -> None:
        env = self._probe_env()
        env["DSH_TOOLS_PATH"] = str(Path(__file__).with_name("fake-define-tool.mjs"))
        probe = Path(__file__).with_name("kitchen_host_probe.mjs")
        completed = subprocess.run(
            ["node", str(probe)],
            cwd=str(Path(__file__).resolve().parents[2]),
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        report = json.loads(completed.stdout)
        self.assertIn("铁锅", report["ts"]["brief"])
        self.assertEqual(report["ts"]["count"], 1)
        self.assertIs(report["ts"]["context_usable"], True)
        self.assertEqual(report["ts"]["blocked_status"], "CONTEXT_UNAVAILABLE")
        self.assertEqual(report["ts"]["blocked_brief"], "")
        self.assertEqual(report["ts"]["blocked_count"], 0)
        self.assertEqual(report["ts"]["blocked_tokens"], 0)
        self.assertIs(report["ts"]["blocked_usable"], False)
        self.assertEqual(report["dsh"]["task_context_id"], self.task_id)
        self.assertEqual(report["dsh"]["scene_id"], "kitchen")
        self.assertEqual(report["dsh"]["scene_version"], "kitchen-v1")
        self.assertIn("铁锅", report["dsh"]["brief"])
        self.assertEqual(report["tool"]["count"], 1)
        self.assertIn("铁锅", report["tool"]["brief"])

    @unittest.skipUnless(
        os.environ.get("MNEMOSYNE_TEST_DESKTOP_ROOT"),
        "requires an external MurasamePet checkout and its .venv",
    )
    def test_pet_and_workspace_hit_the_same_node(self) -> None:
        desktop = Path(os.environ["MNEMOSYNE_TEST_DESKTOP_ROOT"]).resolve()
        host_python = desktop / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.assertTrue((desktop / "Murasame").is_dir(), f"Murasame package missing from {desktop}")
        self.assertTrue(host_python.is_file(), f"Host interpreter missing: {host_python}")
        host_env = self._probe_env()
        host_env["MNEMOSYNE_TEST_DESKTOP_ROOT"] = str(desktop)
        host_env["K1_QUERY"] = "宿主记录"
        host_env["K1_DATA_DIR"] = self.tmp.name
        host_probe = Path(__file__).with_name("kitchen_pet_workspace_probe.py")
        host = subprocess.run(
            [str(host_python), str(host_probe)],
            env=host_env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(host.returncode, 0, host.stderr)
        host_report = json.loads(host.stdout)
        self.assertIn("铁锅", host_report["pet_brief"])
        self.assertEqual(host_report["pet_detail"], "scene_version_mismatch")
        self.assertIs(host_report["pet_usable"], False)
        self.assertIn("铁锅", host_report["ws_brief"])
        self.assertEqual(host_report["ws_detail"], "scenario_required")
        self.assertIs(host_report["ws_usable"], False)


if __name__ == "__main__":
    unittest.main()
