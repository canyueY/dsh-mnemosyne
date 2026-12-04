import base64
import hashlib
import io
import json
import os
from pathlib import Path
import time
import wave

from fastapi.testclient import TestClient
from PIL import Image

from cognitive_memory.api.app import create_app
from cognitive_memory.bootstrap import build_context
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.governance.access import AccessContext
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.retrieval.dream_store import run_dream, scoped_cards
from cognitive_memory.retrieval.mcre_sources import scenario_scope, sources_for_bank
from cognitive_memory.scenario.store import ScenarioStore
from cognitive_memory.tms.models import BeliefStatus, Justification
from cognitive_memory.tms.store import TmsStore


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _fixture(scope, *, offset=0):
    frame = io.BytesIO()
    Image.new("RGB", (20, 20), (170, 20, 60)).save(frame, format="PNG")
    wav = io.BytesIO()
    pcm = b"".join(i.to_bytes(2, "little") for i in range(16000))
    with wave.open(wav, "wb") as clip:
        clip.setnchannels(1)
        clip.setsampwidth(2)
        clip.setframerate(16000)
        clip.writeframes(pcm)
    key = "capture:96ca216a-31a6-4bb6-af5a-cd633f6c647b"
    root = "sense-now:" + key

    def item(eid, kind, lo, hi, content, provenance=None):
        text = isinstance(content, str)
        data = content.encode() if text else content
        return {"id": eid, "kind": kind, "ref": f"evidence://{key}/{kind}/{eid}",
                "start_ms": offset + lo, "end_ms": offset + hi, "sha256": _sha(data),
                "index_content_hash": "sha256:" + _sha(data), "provenance": provenance or {},
                **({"text": content} if text else {"content_base64": base64.b64encode(data).decode()})}
    picture = item("png" + str(offset), "frame", 200, 200, frame.getvalue())
    audio = item("wav" + str(offset), "audio", 0, 1000, wav.getvalue())
    screen = item("ocr" + str(offset), "ocr", 200, 200, "inventory total: 12 units", {
        "derived_from": [picture["id"]], "source_sha256": [picture["sha256"]],
        "regions": [{"text": "inventory total: 12 units", "x": 4, "y": 5, "width": 7, "height": 8}],
    })
    speech = item("asr" + str(offset), "asr", 200, 500, "inventory total: 13 units", {
        "derived_from": [audio["id"]], "source_sha256": [audio["sha256"]],
        "episode_segments": [{"text": "inventory total: 13 units", "startMs": offset + 200,
                              "endMs": offset + 500, "words": []}],
    })
    episode = _sha(json.dumps([root, offset, 4000], separators=(",", ":")).encode())
    return {"bank_id": "personal", "scope": scope, "video_key": key, "index_version": "capture-fixture",
            "userConfirmed": True, "episode": {"startMs": offset, "episodeId": episode},
            "protocol": "sensenow.capture.v1", "idempotency_key": episode, "evidence": [picture, audio, screen, speech]}, pcm


def test_sensenow_mcp_review_artifacts_mcre_and_revocation(tmp_path, monkeypatch):
    monkeypatch.setenv("MNEMOSYNE_SENSENOW_MCP", "1")
    runtime = build_context(data_dir=str(tmp_path), token="node-fixture")
    db = runtime.db
    service = runtime.service
    bank = "personal"
    agent = "sense-fixture"
    scenario = ScenarioStore(db)
    register_agent(db, agent_id=agent)
    grant = issue_grant(db, agent, permissions=["memory.read", "memory.write"], banks=[bank])
    token = grant["agent_token"]
    scope = scenario.create_scenario(name="scope", owner=agent, status="active")["scenario"]["id"]
    task = scenario.create_task_context(principal=agent, scenario_id=scope, allowed_banks=[bank])["task_context"]["id"]
    claims = ClaimStore(db)
    old = claims.propose_from_text("inventory total: 10 units", bank_id=bank)["claim_id"]
    secret = claims.propose_from_text("inventory total: 9 units", bank_id=bank)["claim_id"]
    dependent = claims.propose_from_text("Inventory is usable.", bank_id=bank)["claim_id"]
    with db.transaction() as conn:
        conn.execute("UPDATE claims SET lifecycle='verified' WHERE id IN (?,?)", (old, secret))
    scenario.add_membership(scope, old, object_kind="Claim", status="confirmed")
    tms = TmsStore(db)
    tms.persist_justification(Justification(justification_id="fixture-just", conclusion_id=dependent, premises=[old]))
    tms.persist_belief(dependent, BeliefStatus.IN)
    assert tms.get_belief(dependent).status == BeliefStatus.IN
    app = create_app(service, access_token="node-fixture")
    client = TestClient(app, client=("127.0.0.1", 40190), base_url="http://127.0.0.1")
    headers = {"Authorization": "Bearer " + token, "X-Agent-Id": agent, "X-Task-Context-Id": task,
               "X-Bank-Id": bank, "X-Sense-Scope": scope, "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18"}

    def request(method, params=None, override=None):
        return client.post("/mcp/sensenow", headers={**headers, **(override or {})},
                           json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})

    def tool(name, args, override=None):
        return request("tools/call", {"name": name, "arguments": args}, override)

    def result(response):
        assert response.status_code == 200, response.text
        output = response.json()["result"]
        assert not output.get("isError"), output
        return json.loads(output["content"][0]["text"])

    assert request("initialize", {"protocolVersion": "2025-06-18"}).json()["result"]["protocolVersion"] == "2025-06-18"
    assert len(request("tools/list").json()["result"]["tools"]) == 2
    body, pcm = _fixture(scope)
    assert tool("sensenow_capture", {**body, "userConfirmed": False}).status_code == 403
    assert tool("sensenow_capture", body, {"Origin": "https://elsewhere.test"}).status_code == 403
    assert tool("sensenow_capture", body, {"X-Task-Context-Id": "other"}).status_code == 403
    assert tool("sensenow_capture", {**body, "bank_id": "team"}).status_code == 403
    wrong_scope = scenario.create_task_context(principal=agent, scenario_id=scope, allowed_banks=[bank],
                                                allowed_scopes=["another-scope"])["task_context"]["id"]
    assert tool("sensenow_capture", body, {"X-Task-Context-Id": wrong_scope}).status_code == 403
    with db.exclusive() as conn:
        assert conn.execute("SELECT COUNT(*) FROM sn_episodes").fetchone()[0] == 0
    captured = result(tool("sensenow_capture", body))
    assert captured["status"] == "NeedsReview" and not captured["origin_verified"] and not captured["knowledge_activated"]
    assert {c["kind"] for c in captured["conflicts"]} == {"audio_screen", "historical_claim"}
    assert secret not in json.dumps(captured)
    assert result(tool("sensenow_capture", body))["idempotent"]
    start = time.perf_counter()
    assert tms.get_belief(dependent).status == BeliefStatus.UNKNOWN
    assert tms.get_belief(old).status == BeliefStatus.UNKNOWN
    print(f"persisted hold, two belief lookups: {(time.perf_counter() - start) * 1000:.3f} ms")
    access = AccessContext("agent", agent, [bank], ["memory.read", "memory.write"], grant["grant"]["id"])
    from cognitive_memory.tms.authorize import TmsAuthzError
    import pytest
    with pytest.raises(TmsAuthzError, match="sense_now_needs_review"):
        tms.propagate_for_access(access, [old], home_bank_id=bank)
    read = {"bank_id": bank, "scope": scope, "run_id": captured["run_id"]}
    png = result(tool("sensenow_read", {**read, "item_id": "ocr0", "anchor_index": 0}))
    assert png["locator"]["bbox"] == [4, 5, 11, 13]
    with Image.open(io.BytesIO(base64.b64decode(png["content_base64"]))) as image:
        assert image.size == (7, 8) and image.getpixel((0, 0)) == (170, 20, 60)
    clip = result(tool("sensenow_read", {**read, "item_id": "asr0", "anchor_index": 0}))
    assert clip["locator"]["firstSample"] == 3200 and clip["locator"]["endSample"] == 8000
    with wave.open(io.BytesIO(base64.b64decode(clip["content_base64"])), "rb") as wav:
        assert wav.readframes(wav.getnframes()) == pcm[6400:16000]
    result(tool("sensenow_capture", _fixture(scope, offset=4000)[0]))
    from cognitive_memory.identity.grants import get_active_grant

    with db.exclusive() as conn:
        scoped = scenario_scope(db, get_active_grant(db, agent), task, bank)
        sources = sources_for_bank(conn, bank, scope=scoped)
        assert len(sources) == 4
        assert len({i.root_id for i in sources.values()}) == 1
        assert len({i.observation.session_id for i in sources.values()}) == 1
        assert all(i.source_locator["source_artifact_verified"] and not i.source_locator["origin_verified"] for i in sources.values())
        assert conn.execute("SELECT lifecycle FROM claims WHERE id=?", (old,)).fetchone()[0] == "verified"
    if os.environ.get("MNEMOSYNE_MCRE_BGE_DIR") and os.environ.get("MNEMOSYNE_MCRE_TOKENIZER"):
        from cognitive_memory.retrieval.mcre_u2 import retrieve

        recalled = retrieve(db, agent_id=agent, token=token, bank=bank, task_id=task,
                            query="inventory total units", token_budget=4096,
                            model_dir=Path(os.environ["MNEMOSYNE_MCRE_BGE_DIR"]),
                            tokenizer_path=Path(os.environ["MNEMOSYNE_MCRE_TOKENIZER"]))
        assert recalled["context_tokens"] <= 4096
        assert recalled["channel_counts"]["dense"] == 1
        assert recalled["source_anchors"]
        assert {a["artifact"]["root_source_id"] for a in recalled["source_anchors"]} == {captured["root_source_id"]}
        for a in recalled["source_anchors"]:
            text = sources[a["observation_id"]].observation.text[a["char_start"]:a["char_end"]]
            assert _sha(text.encode()) == a["quote_sha256"]
        print(f"real BGE/BPE: {recalled['context_tokens']} tokens, {len(recalled['source_anchors'])} exact source anchors")
    dreams = run_dream(db, agent_id=agent, token=token, bank=bank, task_id=task)
    assert dreams["cards_created"] == 2 and dreams["llm_calls"] == 0
    assert revoke_grant(db, agent, reason="acceptance")["ok"]
    assert tool("sensenow_read", read).status_code == 403
    assert tool("sensenow_capture", body).status_code == 403
    fresh = issue_grant(db, agent, permissions=["memory.read", "memory.write"], banks=[bank])["agent_token"]
    stale = tool("sensenow_read", read, {"Authorization": "Bearer " + fresh})
    assert stale.status_code == 200 and stale.json()["result"]["isError"]
    assert "episode_unavailable" in stale.text and "inventory total" not in stale.text
    with db.exclusive() as conn:
        assert not sources_for_bank(conn, bank, scope=scoped)
        assert not scoped_cards(conn, bank, sources)
        assert conn.execute("SELECT COUNT(*) FROM sn_episodes WHERE state='STALE'").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM derived_cards WHERE status='STALE'").fetchone()[0] == 2
    db.close()
