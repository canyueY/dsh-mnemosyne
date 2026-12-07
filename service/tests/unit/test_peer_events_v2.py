from contextlib import closing

from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant


BASE = "/api/v1/events/peer"


def grant(db, agent_id, bank):
    register_agent(db, agent_id=agent_id)
    result = issue_grant(db, agent_id, permissions=["memory.read", "memory.write"], banks=[bank])
    return {"X-Agent-Id": agent_id, "X-Agent-Token": result["agent_token"]}


def test_peer_delivery_negotiation_dedup_ack_and_v1_projection(tmp_path):
    ctx = build_context(data_dir=str(tmp_path), token="ephemeral-test-node")
    with closing(ctx.db), TestClient(ctx.app) as client:
        sender, receiver = (grant(ctx.db, agent, "personal") for agent in ("sender", "receiver"))
        outsider = grant(ctx.db, "outsider", "projects")
        assert client.get(BASE + "/contract?versions=1,2&require=review_status", headers=receiver).json()["schema_version"] == 2
        assert client.get(BASE + "/contract?versions=1&require=review_status", headers=receiver).status_code == 406
        assert client.get(BASE + "/contract?versions=1", headers=receiver).json()["schema_version"] == 1
        notice = {"bank_id": "personal", "recipient": "receiver", "delivery_key": "d1",
                  "schema_version": 2, "code": "needs_review", "correlation_id": "corr-test"}
        assert client.post(BASE, headers=sender, json={**notice, "future": "unknown"}).status_code == 422
        first = client.post(BASE, headers=sender, json=notice)
        assert first.status_code == 200, first.text
        ref = first.json()["event_id"]
        assert client.post(BASE, headers=sender, json=notice).json() == {"event_id": ref, "duplicate": True, "state": "accepted"}
        assert client.post(BASE, headers=sender, json={**notice, "code": "deferred"}).status_code == 409
        assert client.get(BASE + "?bank_id=personal", headers=outsider).status_code == 403
        old = client.get(BASE + "?bank_id=personal&version=1", headers=receiver).json()["events"][0]
        assert old["downgraded"] and old["payload"]["code"] == "candidate" and "correlation_id" not in old["payload"]
        url = BASE + "?bank_id=personal"
        modern = client.get(url, headers=receiver).json()
        assert client.get(url, headers=receiver).json() == modern
        assert modern["events"][0]["payload"]["code"] == "needs_review"
        assert "agent.notice" not in client.get("/api/v1/events/stream", headers={"X-Memory-Token": "ephemeral-test-node"}).text
        ack = BASE + f"/{ref}/ack?bank_id=personal"
        assert client.post(ack, headers=sender).status_code == 404
        assert client.post(ack, headers=receiver).json()["duplicate"] is False
        assert client.post(ack, headers=receiver).json()["duplicate"] is True
        assert client.get(url, headers=receiver).json()["events"] == []
        assert client.post(BASE, headers=sender, json={**notice, "schema_version": 1}).status_code == 406
        legacy = {k: v for k, v in notice.items() if k != "correlation_id"}
        legacy.update(schema_version=1, code="candidate", delivery_key="d2")
        assert client.post(BASE, headers=sender, json=legacy).is_success
        assert client.get(url, headers=receiver).json()["events"][0]["schema_version"] == 2
        revoke_grant(ctx.db, "receiver")
        assert client.get(url, headers=receiver).status_code == 403
