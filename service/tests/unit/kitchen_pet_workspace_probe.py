# -*- coding: utf-8 -*-
"""Pet and Workspace calls against an already running isolated node."""
import json
import os
import sys
from pathlib import Path

desktop = next(parent for parent in Path(__file__).resolve().parents if (parent / "Murasame").is_dir())
sys.path.insert(0, str(desktop))
sys.path.insert(0, str(desktop / "tools"))

from Murasame.cognitive_memory_bridge import retrieve_memories
from mnemosyne_client import bank_request

base = os.environ["K1_BASE_URL"]
task = os.environ["K1_TASK"]
agent = os.environ["K1_AGENT"]
agent_token = os.environ["K1_AGENT_TOKEN"]
data_dir = os.environ["K1_DATA_DIR"]
cfg = {
    "cognitive_memory": {
        "enable": False,
        "auto_start": False,
        "base_url": base,
        "token": "node-token",
        "data_dir": data_dir,
    }
}
pet = retrieve_memories(os.environ["K1_QUERY"], cfg, force=True, top_k=1, scene_id="kitchen", scene_version="kitchen-v1")
missing = retrieve_memories(
    os.environ["K1_QUERY"], cfg, force=True, scene_id="kitchen", scene_version="kitchen-missing"
)
os.environ["MNEMOSYNE_BANK_URL"] = base
allowed = bank_request(
    "/api/v1/retrieve",
    method="POST",
    body={"query": os.environ["K1_QUERY"], "force": True, "limit": 1, "scene_id": "kitchen", "scene_version": "kitchen-v1"},
    extra_headers={"X-Agent-Id": agent, "X-Agent-Token": agent_token, "X-Task-Context-Id": task},
)
denied = bank_request(
    "/api/v1/retrieve",
    method="POST",
    body={"query": os.environ["K1_QUERY"], "force": True, "scene_id": "kitchen"},
    extra_headers={"X-Agent-Id": agent, "X-Agent-Token": agent_token},
)
print(json.dumps({
    "pet_brief": pet.get("brief"),
    "pet_detail": missing.get("detail"),
    "pet_usable": missing.get("context_usable"),
    "ws_brief": allowed.get("brief"),
    "ws_detail": denied.get("detail"),
    "ws_usable": denied.get("context_usable"),
}, ensure_ascii=False))
