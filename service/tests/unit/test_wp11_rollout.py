from contextlib import closing
from pathlib import Path
import sqlite3
import sys

import pytest
from fastapi.testclient import TestClient

from cognitive_memory.bootstrap import build_context
from cognitive_memory.identity.grants import hash_token
from cognitive_memory.release import delivery, rollout
from tests.unit.test_wp11_delivery import approve, release


def test_signed_rollout_refuses_out_of_order_and_preserves_post_write_banks(tmp_path, monkeypatch):
    plan, baseline, original = release(tmp_path, 40, monkeypatch)
    with closing(sqlite3.connect(original)) as conn, conn:
        sql = """INSERT INTO agent_grants
                 (id,agent_id,token_hash,permissions_json,banks_json,created_at,updated_at)
                 VALUES(?,?,?,'["memory.read","memory.write"]','["personal"]','2020','2020')"""
        conn.executemany(sql, [(name, name, hash_token(name)) for name in ("pilot", "reader")])
    baseline_sha = delivery._sha(original)
    plan["rollout"] = {"canary_grants": ["pilot"], "backup_ms": 60_000, "restore_ms": 60_000}
    staged = delivery.stage(plan, install=lambda *_: sys.executable)
    work = Path(staged["workspace"])
    candidate = work / "candidate"
    node = {"X-Memory-Token": "fixture"}
    pilot = {"X-Agent-Id": "pilot", "X-Agent-Token": "pilot"}
    reader = {"X-Agent-Id": "reader", "X-Agent-Token": "reader"}

    def advance(action):
        return rollout.advance(plan, work, action, *approve(plan, work, action, tmp_path))

    assert "canary_binding" not in delivery.status(plan, work)
    with pytest.raises(delivery.Gate, match="phased_rollout_required"):
        delivery.switch(plan, work, *approve(plan, work, "promote", tmp_path))
    advance("mirror")
    assert delivery.status(plan, work)["active"] == baseline
    with pytest.raises(delivery.Gate, match="rollout_check_not_passed"):
        rollout.record_check(plan, work, "mirror", {"queries": 2, "matches": 1, "write_denied": True})
    rollout.record_check(plan, work, "mirror", {"queries": 2, "matches": 2, "write_denied": True})
    advance("canary")
    assert "cutover_binding" not in delivery.status(plan, work)

    mode = delivery.status(plan, work)["active"]
    ctx = build_context(data_dir=str(candidate), token="fixture", managed_release=mode)
    with closing(ctx.db), TestClient(ctx.app) as client:
        notice = {"bank_id": "personal", "recipient": "reader", "delivery_key": "on", "schema_version": 1,
                  "code": "candidate"}
        path = "/api/v1/events/peer"
        assert client.post(path, headers=node, json=notice).status_code == 403
        assert client.post(path, headers=reader, json={**notice, "recipient": "pilot"}).status_code == 403
        accepted = client.post(path, headers=pilot, json=notice)
        assert accepted.is_success, accepted.text
    rollout.record_check(plan, work, "canary", {
        "event_id": accepted.json()["event_id"], "denied": 2, "second_writer_refused": True,
    })
    advance("cutover")

    with pytest.raises(delivery.Gate, match="active_writer_export_rollback_required"):
        delivery.switch(plan, work, *approve(plan, work, "rollback", tmp_path), rollback=True)
    exported = rollout.export(plan, work)
    approved = approve(plan, work, "export_rollback", tmp_path)
    with closing(sqlite3.connect(delivery._db(candidate))) as conn, conn:
        conn.execute("UPDATE memories SET version=2,content='later write' WHERE id='memo'")
    with pytest.raises(delivery.Gate, match="candidate_changed_after_export"):
        rollout.advance(plan, work, "export_rollback", *approved)
    refreshed = rollout.export(plan, work)
    assert refreshed["package"] != exported["package"]
    package = work / refreshed["package"]
    tampered = package / "data" / "source.png"
    tampered.write_bytes(b"tampered")
    with pytest.raises(delivery.Gate, match="compensation_package_changed"):
        advance("export_rollback")
    tampered.write_bytes(b"fixture source")
    assert advance("export_rollback")["active"] == baseline
    assert delivery._sha(original) == baseline_sha
    with closing(delivery._ro(delivery._db(package))) as conn:
        assert conn.execute("SELECT version,content FROM memories WHERE id='memo'").fetchone() == (2, "later write")
        assert conn.execute("SELECT count(*) FROM events WHERE event_type='agent.notice'").fetchone() == (1,)
