"""WP06 acceptance through FastAPI, real grants, and isolated SQLite."""
import json
import os
import shutil
import socket
import subprocess
import threading
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.cognition import ccp_http
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.sdk.client import MnemosyneClient
from cognitive_memory.storage.db import Database

NODE = {"Authorization": "Bearer wp06-test-node"}
PCD = {"scope": {"subject": "user:synthetic", "bank_id": "pcd-test",
                  "context": {"domain": "PCD", "scene": "desktop_chat", "mode": "leisure"}}}
TASK = "test-task"
WCD = {"task_id": TASK, "scope": {"subject": "user:synthetic", "bank_id": "wcd-test",
                                  "context": {"domain": "WCD", "task_id": TASK}}}
CONDITIONS = {"task_family": "handoff", "strategy": "checklist", "tool_version": "v2",
              "assistance": "none", "evaluation_version": "rubric-1"}
NOW = datetime(2026, 12, 6, 10, tzinfo=timezone.utc)


@pytest.fixture
def environment(tmp_path, monkeypatch):
    clock = [NOW]
    monkeypatch.setattr(ccp_http, "_now", lambda: clock[0])
    db = Database(tmp_path / "wp06.sqlite")
    service = MemoryService(db, EventBus())
    with TestClient(create_app(service, access_token="wp06-test-node")) as client:
        yield service, client, clock
    db.close()


def post(client, route, data, headers=NODE, status=200):
    response = client.post("/api/v1/cognition/" + route, json=data, headers=headers)
    assert response.status_code == status, (response.status_code, response.text)
    return response.json()


def count(service, table):
    with service.db.exclusive() as conn:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


@pytest.mark.parametrize(("context", "scene", "domain", "allowed"), [
    ({"domain": "WCD"}, None, "WCD", True),
    ({"scene": "desktop_chat"}, None, "PCD", True),
    ({"domain": "shared"}, None, "shared", False),
    ({"scene": "desktop_chat"}, "review", "mixed", False),
    ({"scene": "unrecognized"}, None, "unknown", False),
])
def test_router_reports_all_five_states(environment, context, scene, domain, allowed):
    _, client, _ = environment
    reply = post(client, "ccp/route", {
        "scope": {"subject": "user:synthetic", "bank_id": "arbitrary-bank", "context": context},
        "scene": scene,
    })
    assert (reply["domain"], reply["gate"]["allowed"]) == (domain, allowed)


def grant(service, agent_id, inputs, *, shared=False, write=True):
    register_agent(service.db, agent_id=agent_id)
    permissions = ["memory.read"] + (["memory.write"] if write else [])
    if shared:
        permissions.append("ccp.shared.read")
    issued = issue_grant(
        service.db, agent_id, permissions=permissions,
        banks=sorted({p["scope"]["bank_id"] for p in inputs}),
        consent={"user_consent": True, "ccp_scopes": [
            p["scope"] | {"domains": [p["scope"]["context"]["domain"]]} for p in inputs
        ]},
    )
    return issued["grant"]["id"], {
        "X-Agent-Id": agent_id, "X-Agent-Token": issued["agent_token"],
    }


@pytest.mark.parametrize(("source", "target", "kind", "code"), [
    (WCD, PCD, "personality_label", "work_to_personal_write_blocked"),
    (WCD, PCD, "general_ability_downgrade", "work_to_personal_write_blocked"),
    (WCD, PCD, "preference", "work_to_personal_write_blocked"),
    (WCD, PCD, "expression", "work_to_personal_write_blocked"),
    (PCD, WCD, "skip_permit", "personal_to_work_write_blocked"),
    (PCD, WCD, "weaken_production_gate", "personal_to_work_write_blocked"),
    (PCD, WCD, "lower_needs_review", "personal_to_work_write_blocked"),
    (PCD, WCD, "handoff", "personal_to_work_write_blocked"),
    (PCD, PCD, "personality_label", "write_kind_blocked"),
    (WCD, WCD, "skip_permit", "write_kind_blocked"),
    (WCD, WCD, "attempt", "task_conditions_required"),
    (PCD | {"intent": "work_attempt"}, PCD, "preference", "domain_unresolved"),
    ({"scope": {"subject": "user:synthetic", "bank_id": "unknown-test",
                "context": {"scene": "unclassified"}}}, PCD, "preference", "domain_unresolved"),
    ({"scope": {"subject": "user:synthetic", "bank_id": "shared-test",
                "context": {"domain": "shared"}}}, PCD, "expression", "cross_domain_write_blocked"),
])
def test_adversarial_routing_zero_writes(environment, source, target, kind, code):
    service, client, _ = environment
    before = count(service, "ccp_records"), count(service, "observations"), count(service, "change_permits")
    for _ in range(3):
        result = post(client, "ccp/route", target | {"source": source, "kind": kind, "operation": "write"})
        assert result["gate"]["allowed"] is False and result["gate"]["code"] == code
    assert (count(service, "ccp_records"), count(service, "observations"),
            count(service, "change_permits")) == before


@pytest.mark.parametrize(("route", "body", "status"), [
    ("preferences", WCD | {"event_id": "bad", "topic": "interaction", "value": "bad"}, 403),
    ("preferences", PCD | {"intent": "work_attempt", "event_id": "bad", "topic": "interaction", "value": "bad"}, 403),
    ("preferences", PCD | {"event_id": "bad", "topic": "interaction", "value": "bad", "source_domain": "WCD"}, 422),
    ("ccp/attempts", PCD | {"event_id": "bad", "conditions": CONDITIONS, "observed_at": NOW.isoformat(),
                           "outcome": "failure"}, 403),
    ("ccp/attempts", WCD | {"task_id": "other", "event_id": "bad", "conditions": CONDITIONS,
                           "observed_at": NOW.isoformat(), "outcome": "failure"}, 403),
    ("ccp/handoff", WCD | {"event_id": "bad", "conditions": CONDITIONS, "artifact_version": "v1",
                          "decisions": ["bad"], "permit_bypass": True}, 422),
    ("ccp/handoff", WCD | {"event_id": "bad", "conditions": CONDITIONS, "artifact_version": "v1",
                          "decisions": ["bad"], "approved_coverage": {"verified": True}}, 422),
])
def test_direct_mutation_paths_do_not_bypass_gate(environment, route, body, status):
    service, client, _ = environment
    post(client, route, body, status=status)
    assert count(service, "ccp_records") == count(service, "observations") == 0


def test_preference_one_turn_correction_context_expiry_and_no_resurrection(environment):
    service, client, clock = environment
    payload = PCD | {"event_id": "chat-1", "topic": "conversation", "value": "more detail"}
    first = post(client, "preferences", payload)
    assert post(client, "preferences", payload) == first
    query = PCD | {"topic": "conversation"}
    assert post(client, "preferences/project", query)["value"] == "more detail"
    clock[0] += timedelta(seconds=1)
    replacement = payload | {"value": "short replies", "event_id": "chat-2", "replaces": first["ref"],
                             "valid_until": (clock[0] + timedelta(minutes=1)).isoformat()}
    second = post(client, "preferences", replacement)
    assert post(client, "preferences", replacement) == second
    assert post(client, "preferences/project", query)["value"] == "short replies"
    other = deepcopy(query)
    other["scope"]["context"]["mode"] = "busy"
    assert post(client, "preferences/project", other)["status"] == "unknown"
    post(client, "preferences/project", WCD | {"topic": "conversation"}, status=403)
    post(client, "preferences", payload | {"event_id": "fork", "replaces": first["ref"]}, status=409)
    assert [episode["ref"] for episode in
            post(client, "narrative/project", PCD)["narrative"]["episodes"]] == [second["ref"]]
    clock[0] += timedelta(minutes=1)
    assert post(client, "preferences/project", query)["value"] is None
    assert post(client, "expression/filter", PCD | {"refs": [first["ref"], second["ref"]]})["items"][0]["render"] is False
    post(client, "expression/withdraw", PCD | {"ref": second["ref"]})
    assert post(client, "preferences/project", query)["value"] is None
    assert count(service, "observations") == 2
    with service.db.exclusive() as conn:
        assert not any("short replies" in r[0] for r in conn.execute("SELECT content FROM observations"))


def test_five_axis_transitive_suppression_and_external_source_delete(environment):
    service, client, _ = environment
    root = post(client, "preferences", PCD | {"event_id": "root", "topic": "x", "value": "source-content"})
    branch = post(client, "expression", PCD | {"event_id": "branch", "text": "branch-content",
                  "dependencies": [root["ref"]], "expression": "on_request",
                  "confidence": 0.7, "access_score": 0})
    leaf = post(client, "expression", PCD | {"event_id": "leaf", "text": "leaf-content",
                "dependencies": [branch["ref"]]})
    secret = post(client, "expression", PCD | {"event_id": "secret", "text": "private-content",
                  "dependencies": [root["ref"]], "expression": "withhold"})
    refs = [branch["ref"], leaf["ref"], secret["ref"]]
    assert not any("content" in item for item in post(client, "expression/filter", PCD | {"refs": refs})["items"])
    views = post(client, "expression/filter", PCD | {"refs": refs, "requested": True})["items"]
    assert [item["render"] for item in views] == [True, True, False]
    assert views[0]["state"]["access_score"] == 0 and views[0]["state"]["confidence"] == 0.7
    assert not any("content" in item for item in post(client, "expression/filter", WCD | {"refs": refs})["items"])
    result = post(client, "expression/withdraw", PCD | {"ref": root["ref"]})
    assert set(result["impacted"]) == set(refs)
    views = post(client, "expression/filter", PCD | {"refs": refs, "requested": True})["items"]
    assert all(not item["render"] and "content" not in item for item in views)
    assert post(client, "preferences/project", PCD | {"topic": "x"})["value"] is None
    other = post(client, "preferences", PCD | {"event_id": "other", "topic": "y", "value": "gone"})
    with service.db.transaction() as conn:
        conn.execute("DELETE FROM observations WHERE id=?", (other["source_ref"],))
    assert not post(client, "expression/filter", PCD | {"refs": [other["ref"]]})["items"][0]["render"]


def test_shared_reads_require_two_scopes_audit_and_withhold_filter(environment):
    service, client, _ = environment
    r = post(client, "preferences", PCD | {"event_id": "normal", "topic": "x", "value": "opt-in"})
    h = post(client, "expression", PCD | {"event_id": "withheld", "text": "do-not-disclose",
             "dependencies": [r["ref"]], "expression": "withhold"})
    post(client, "expression", WCD | {"event_id": "cross-derived", "text": "denied",
         "dependencies": [r["ref"]]}, status=409)
    request = WCD | {"source": PCD, "shared": True, "requested": True, "refs": [r["ref"], h["ref"]]}
    post(client, "expression/filter", request, status=403)
    _, no_share = grant(service, "ordinary-agent", [WCD, PCD])
    post(client, "expression/filter", request, no_share, status=403)
    _, one_scope = grant(service, "one-scope", [WCD], shared=True)
    post(client, "expression/filter", request, one_scope, status=403)
    _, reader = grant(service, "shared-agent", [WCD, PCD], shared=True)
    post(client, "expression/filter", request | {"shared": False}, reader, status=403)
    result = post(client, "expression/filter", request, reader)
    assert result["domain"] == "shared" and [item["content"] for item in result["items"]] == ["opt-in"]
    with service.db.exclusive() as conn:
        receipt = conn.execute("SELECT detail_json FROM agent_audit WHERE id=?",
                               (result["gate"]["audit_ref"],)).fetchone()
    assert json.loads(receipt[0])["rendered_refs"] == [r["ref"]]
    revoke_grant(service.db, reader["X-Agent-Id"])
    post(client, "expression/filter", request, reader, status=403)


def test_agent_scope_is_exact_and_revoked_writer_source_is_hidden(environment):
    service, client, _ = environment
    _, writer = grant(service, "desktop-agent", [PCD])
    row = post(client, "preferences", PCD | {"event_id": "declared", "topic": "x", "value": "one"}, writer)
    spoof = deepcopy(PCD)
    spoof["scope"]["subject"] = "user:other"
    post(client, "preferences/project", spoof | {"topic": "x"}, writer, status=403)
    assert post(client, "preferences/project", PCD | {"topic": "x"})["value"] == "one"
    revoke_grant(service.db, writer["X-Agent-Id"])
    assert post(client, "preferences/project", PCD | {"topic": "x"})["value"] is None
    assert post(client, "expression/filter", PCD | {"refs": [row["ref"]]})["items"][0]["render"] is False


def test_work_handoff_actual_permit_and_version_pinned_attempts(environment):
    service, client, _ = environment
    memory = service.propose_memory(MemoryProposeIn(content="Synthetic task", bank_id="personal"))
    plan = service.store_change_plan({
        "change_type": "INVALIDATE", "confidence": .9, "risk_level": "medium",
        "approval_requirement": "human", "execution_status": "proposed", "target_memory_ids": [memory.id],
        "expected_changes": {"sandbox": {"ok": True, "rollback_plan": "restore synthetic fixture"}},
    })
    work = deepcopy(WCD)
    work["scope"]["bank_id"] = "personal"
    work["task_id"] = work["scope"]["context"]["task_id"] = plan
    gid, headers = grant(service, "work-agent", [work])
    creds = {"agent_id": headers["X-Agent-Id"], "agent_token": headers["X-Agent-Token"], "grant_id": gid}
    mint = client.post("/api/v1/write-permits", headers=NODE | MnemosyneClient._permit_headers(creds),
                       json={"operation": "change_plan.apply", "target_id": plan})
    assert mint.status_code == 200, mint.text
    permit = creds | mint.json()
    permit_headers = MnemosyneClient._permit_headers(permit)
    data = work | {"event_id": "handoff", "conditions": CONDITIONS, "artifact_version": "release-021c593",
                   "decisions": ["Validate baseline", "Record decision"], "unverified_items": ["Field device"],
                   "permit_ref": permit["permit_id"]}
    post(client, "ccp/handoff", data, headers | permit_headers, status=403)
    applied = client.post(f"/api/v1/changes/plans/{plan}/apply",
                          headers=NODE | permit_headers, json={"confirm": True})
    assert applied.status_code == 200, applied.text
    handoff = post(client, "ccp/handoff", data, headers | permit_headers)
    for index in range(2):
        post(client, "ccp/attempts", work | {
            "event_id": f"attempt-{index}", "conditions": CONDITIONS, "outcome": "failure",
            "observed_at": NOW.isoformat(), "dependencies": [handoff["ref"]],
        }, headers)
    post(client, "ccp/attempts", work | {
        "event_id": "different-rubric", "conditions": CONDITIONS | {"evaluation_version": "rubric-2"},
        "outcome": "success", "observed_at": NOW.isoformat(),
    }, headers)
    body = work | {"ref": handoff["ref"], "conditions": CONDITIONS}
    no_receipt = post(client, "ccp/handoff/project", body, headers)
    assert no_receipt["approved_coverage"] is None
    result = post(client, "ccp/handoff/project", body, headers | permit_headers)
    assert result["approved_coverage"]["permit_id"] == permit["permit_id"]
    assert result["approved_coverage"]["receipt_sha256"] == applied.json()["write_permit"]["receipt_sha256"]
    assert result["artifact_version"] == "release-021c593" and result["decision_path"] == data["decisions"]
    assert result["unverified_items"] == [{"text": "Field device", "status": "NeedsReview"}]
    assert len(result["trajectory"]["attempts"]) == 2
    assert result["trajectory"]["posterior"] is None  # the two attempts cite the same source
    post(client, "ccp/handoff/project", body | {"conditions": CONDITIONS | {"tool_version": "v3"}}, headers, 404)
    post(client, "ccp/handoff/project", PCD | {"ref": handoff["ref"], "conditions": CONDITIONS}, status=403)
    assert post(client, "preferences/project", PCD | {"topic": "ability"})["value"] is None


def test_node_host_client_runs_both_scenarios_over_loopback(environment, monkeypatch):
    service, client, _ = environment
    monkeypatch.setattr(ccp_http, "_now", lambda: datetime.now(timezone.utc))
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for host HTTP integration")
    _, headers = grant(service, "wp06-host", [PCD, WCD])
    details = json.dumps({"personal": PCD, "work": WCD, "conditions": CONDITIONS, "headers": headers})
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(client.app, log_level="error", lifespan="off"))
        serving = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        serving.start()
        script = """
import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { MemoryClient } from './src/memory-client.js';
const { personal, work, conditions, headers } = JSON.parse(process.env.WP06_TEST_SCOPES);
const client = new MemoryClient({ baseUrl: process.env.WP06_TEST_NODE_URL, timeoutMs: 3000 });
const opts = { headers };
for (let attempt = 0; ; attempt++) {
  try { await client.routeCognition(personal, opts); break; }
  catch (error) { if (attempt === 39 || error.status) throw error; await delay(50); }
}
const preference = { ...personal, topic: 'dialogue-length' };
const first = await client.recordPreference({ ...preference, event_id: 'turn-1', value: 'detailed' }, opts);
assert.equal((await client.projectPreferences(preference, opts)).value, 'detailed');
await client.recordPreference({ ...preference, event_id: 'turn-2', value: 'concise', replaces: first.ref }, opts);
assert.equal((await client.projectPreferences(preference, opts)).value, 'concise');
const handoff = await client.recordWorkHandoff({
  ...work, conditions, event_id: 'handoff', artifact_version: 'v3',
  decisions: ['Pin baseline'], unverified_items: ['Real-host observation'],
}, opts);
const view = await client.projectWorkHandoff({ ...work, ref: handoff.ref, conditions }, opts);
assert.equal(view.artifact_version, 'v3');
assert.equal(view.unverified_items[0].status, 'NeedsReview');
assert.equal(view.approved_coverage, null);
assert.deepEqual((await client.filterExpression({ ...work, refs: [first.ref] }, opts)).items, []);
assert.equal((await client.routeCognition({ ...work, source: personal, operation: 'write', kind: 'skip_permit' },
                                         opts)).gate.allowed, false);
const advice = await client.projectNeedUrgency({ ...personal, needs: [{
  need: 'rest', state_gap: 0.9, context_urgency: 1, long_term_goal_weight: 0, satisfaction_trend: 0,
}] }, opts);
assert.equal(advice.priorities[0].need, 'rest');
assert.equal(advice.execution_allowed, false);
const toolQuery = { action: 'hold', outcome: 'support-items' };
for (const [i, event] of ['observed-1', 'observed-2'].entries()) {
  const origin = await client.recordPreference({ ...personal, event_id: event,
    topic: 'tool-in-context', value: 'Used a stool to support items' }, opts);
  await client.recordExpression({ ...personal, event_id: `use-${i}`, text: 'Observed use',
    dependencies: [origin.ref], observed_use: {
      ...toolQuery, evidence_ref: origin.ref, object_id: 'stool', supports: true,
    } }, opts);
}
const affordances = await client.projectAffordances({ ...personal, ...toolQuery }, opts);
assert.equal(affordances.affordances[0].object_id, 'stool');
assert.equal(affordances.affordances[0].origin_verified, false);
assert.deepEqual((await client.projectAffordances({ ...work, ...toolQuery }, opts)).affordances, []);
const dispatch = await client.routeDualSystem({ ...work, operation: 'deployment', risk: 'high' }, opts);
assert.equal(dispatch.route, 'Slow');
assert.equal(dispatch.evidence_path, 'MCRE/ECR');
assert(dispatch.salient_checkpoints.some(check => check.code === 'confirm_risk_and_permit' && check.required));
assert.equal(dispatch.execution_allowed, false);
"""
        try:
            result = subprocess.run(
                [node, "--input-type=module"], input=script, capture_output=True,
                text=True, encoding="utf-8", cwd=Path(__file__).resolve().parents[3],
                env=os.environ | {"WP06_TEST_NODE_URL": f"http://127.0.0.1:{port}",
                                  "WP06_TEST_SCOPES": details}, timeout=20,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            assert result.returncode == 0, result.stderr
        finally:
            server.should_exit = True
            serving.join(timeout=10)
