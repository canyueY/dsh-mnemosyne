import base64
import hashlib
import io

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent
from cognitive_memory.storage.db import Database


@pytest.fixture
def bank(tmp_path):
    db = Database(tmp_path / "memory.db")
    service = MemoryService(db, EventBus())
    http = TestClient(create_app(service, access_token="node-secret"))
    headers = {}
    for actor, banks, permissions in [
        ("sense-host", ["sense-test"], ["memory.read", "memory.write"]),
        ("other", ["other-bank"], ["memory.read", "memory.write"]),
        ("reader", ["sense-test"], ["memory.read"]),
    ]:
        register_agent(db, agent_id=actor)
        grant = issue_grant(db, actor, banks=banks, permissions=permissions)
        headers[actor] = {"X-Agent-Id": actor, "X-Agent-Token": grant["agent_token"]}
    yield db, http, headers
    http.close()
    db.close()


def _capture_payload(video_key="file:probe", idem="cap-1"):
    image = io.BytesIO()
    Image.new("RGB", (16, 16), (50, 80, 110)).save(image, format="PNG")
    data = image.getvalue()
    return {
        "protocol": "sensenow.capture.v1",
        "bank_id": "sense-test",
        "scope": "capture/mnemosyne",
        "video_key": video_key,
        "index_version": "r1",
        "idempotency_key": idem,
        "claim": "Mnemosyne retrieval P95 latency is 0.445 ms.",
        "evidence": [
            {
                "id": "EVID_probe",
                "kind": "frame",
                "ref": f"evidence://{video_key}/frame/FRAME_probe",
                "start_ms": 0,
                "end_ms": 0,
                "index_content_hash": "sha256:" + hashlib.sha256(Image.open(io.BytesIO(data)).convert("RGB").tobytes()).hexdigest(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "content_base64": base64.b64encode(data).decode(),
                "provenance": {"adapter": "storyboard-indexer", "version": "1"},
            }
        ],
    }


def test_source_revocation_marks_stale_blocks_reread_and_lists_revocations(bank):
    db, http, headers = bank
    cap = http.post("/api/v1/cognition/sensenow/captures", json=_capture_payload(), headers=headers["sense-host"])
    assert cap.status_code == 200, cap.text
    receipt = cap.json()
    run_id = receipt["run_id"]
    root = "sense-now:file:probe"

    rev = http.post(
        "/api/v1/cognition/sensenow/revocations",
        json={"bank_id": "sense-test", "root_source_id": root, "reason": "user_revoked"},
        headers=headers["sense-host"],
    )
    assert rev.status_code == 200, rev.text
    rev_body = rev.json()
    assert rev_body["ok"] is True
    assert rev_body["revoked_count"] == 1
    assert run_id in rev_body["stale_run_ids"]
    assert rev_body["stale_propagated"] is True

    reread = http.get(f"/api/v1/cognition/sensenow/captures/{run_id}", headers=headers["sense-host"])
    assert reread.status_code == 403
    assert reread.json()["detail"]["code"] == "capture_revoked"

    with db.exclusive() as conn:
        ev = conn.execute("SELECT validation_state FROM evidences WHERE id=?", (receipt["evidence_ids"][0],)).fetchone()
        assert ev["validation_state"] == "revoked"

    pulled = http.get("/api/v1/cognition/sensenow/revocations", params={"bank_id": "sense-test"}, headers=headers["reader"])
    assert pulled.status_code == 200, pulled.text
    assert root in pulled.json()["revoked_root_source_ids"]

    pulled_future = http.get(
        "/api/v1/cognition/sensenow/revocations",
        params={"bank_id": "sense-test", "since": "2099-01-01T00:00:00+00:00"},
        headers=headers["reader"],
    )
    assert pulled_future.status_code == 200
    assert pulled_future.json()["revoked_root_source_ids"] == []


def test_evolution_event_sync_and_priors_query_respect_utility_not_truth(bank):
    db, http, headers = bank
    cap = http.post("/api/v1/cognition/sensenow/captures", json=_capture_payload(), headers=headers["sense-host"])
    assert cap.status_code == 200
    claim_id = cap.json()["claim_id"]

    evo_body = {
        "bank_id": "sense-test",
        "event_id": "evo_001",
        "policy_version": "v2",
        "partition_scope": "topic:mnemosyne",
        "event_type": "EVOLVE",
        "trigger_decision_ids": ["dec_1", "dec_2"],
        "source_root_ids": ["sense-now:file:probe"],
        "patch_diff": {"added_lexicon": ["Mnemosyne", "Tarjan"]},
        "reverted_rule_ids": [],
    }
    evo = http.post("/api/v1/cognition/sensenow/evolution-events", json=evo_body, headers=headers["sense-host"])
    assert evo.status_code == 200, evo.text
    assert evo.json()["synced"] is True
    assert evo.json()["auto_verified"] is False
    assert evo.json()["knowledge_activated"] is False

    again = http.post("/api/v1/cognition/sensenow/evolution-events", json=evo_body, headers=headers["sense-host"])
    assert again.status_code == 200 and again.json()["idempotent"] is True

    conflict = {**evo_body, "policy_version": "v3"}
    assert http.post("/api/v1/cognition/sensenow/evolution-events", json=conflict, headers=headers["sense-host"]).status_code == 409

    with db.exclusive() as conn:
        claim = conn.execute("SELECT verification_status FROM claims WHERE id=?", (claim_id,)).fetchone()
        assert claim["verification_status"] == "unverified"

    priors = http.post(
        "/api/v1/cognition/sensenow/priors/query",
        json={"bank_id": "sense-test", "topic_hint": "Mnemosyne", "keywords": ["latency"]},
        headers=headers["reader"],
    )
    assert priors.status_code == 200, priors.text
    pdata = priors.json()
    assert "Mnemosyne" in pdata["entity_lexicon"]
    assert "Tarjan" in pdata["entity_lexicon"]
    assert "capture/mnemosyne" in pdata["active_task_keywords"]
    assert any(c["claim_id"] == claim_id for c in pdata["known_claim_summaries"])


def test_phase_d_endpoints_enforce_agent_and_bank_boundaries(bank):
    _, http, headers = bank
    node_hdr = {"Authorization": "Bearer node-secret"}
    assert http.post("/api/v1/cognition/sensenow/revocations", json={"bank_id": "sense-test", "root_source_id": "r1"}, headers=node_hdr).status_code == 403
    assert http.post("/api/v1/cognition/sensenow/revocations", json={"bank_id": "sense-test", "root_source_id": "r1"}, headers=headers["reader"]).status_code == 403
    assert http.post("/api/v1/cognition/sensenow/revocations", json={"bank_id": "sense-test", "root_source_id": "r1"}, headers=headers["other"]).status_code == 404
    assert http.get("/api/v1/cognition/sensenow/revocations", params={"bank_id": "sense-test"}, headers=headers["other"]).status_code == 404
    assert http.post("/api/v1/cognition/sensenow/priors/query", json={"bank_id": "sense-test"}, headers=headers["other"]).status_code == 404
    assert http.post("/api/v1/cognition/sensenow/evolution-events", json={
        "bank_id": "sense-test", "event_id": "e1", "policy_version": "v1", "partition_scope": "global",
        "event_type": "EVOLVE", "trigger_decision_ids": [], "source_root_ids": [], "patch_diff": {},
    }, headers=headers["reader"]).status_code == 403
