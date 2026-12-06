"""WP07 acceptance against real HTTP handlers, scoped Permits and temporary SQLite."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.governance import governed_operations
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.sdk.client import MnemosyneClient
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy import policy_http
from cognitive_memory.strategy.evaluation import evaluate_policy
from cognitive_memory.strategy.policy_compiler import digest
from cognitive_memory.strategy.policy_ir import Kind
from cognitive_memory.strategy.work_experience import attribute

BASE = "/api/v1/cognition/wp07"
SECRET = "isolated-wp07-node"
NODE = {"Authorization": f"Bearer {SECRET}"}
SCOPE = {"subject": "user:fixture", "bank_id": "projects",
         "context": {"domain": "WCD", "scene": "work", "task_id": "task-fixture"}}


@pytest.fixture
def service(tmp_path):
    db = Database(tmp_path / "wp07.sqlite")
    service = MemoryService(db, EventBus())
    ensure_default_banks(db)
    yield service
    db.close()


@pytest.fixture
def api(service):
    with TestClient(create_app(service, access_token=SECRET, wp07_operations=True, u3_observability=True),
                    headers=NODE) as client:
        yield client


def fixture_ir(*, kind="procedure", host="dsh", policy_id="review", effect=None):
    at = datetime.now(timezone.utc)
    steps = [
        {"step_id": "inspect"},
        {"step_id": "finish", "needs": ["inspect"], "conditions": ["human-reviewed"]},
    ]
    if effect:
        steps[1]["action"] = effect
    return {"policy_id": policy_id, "policy_version": "v1", "kind": kind, "host": host,
            "subject": SCOPE["subject"], "bank_id": "projects", **SCOPE["context"],
            "goal": "preserve-goal", "hard_constraints": ["original-scope"],
            "success_criteria": ["artifact-present"], "valid_until": (at + timedelta(hours=1)).isoformat(),
            "steps": steps, "effect_manifest": [effect] if effect else []}


def checkpoint(**overrides):
    return {"effect_id": "effect-fixture", "operation": "checkpoint.create",
            "bank_id": "projects", "domain": "WCD", "target_id": "checkpoint-fixture"} | overrides


def request(client, endpoint, payload, status=200, **kwargs):
    response = client.post(endpoint, json=payload, **kwargs)
    assert response.status_code == status, (response.status_code, response.text)
    return response.json()


def compile_ir(client, ir):
    reply = request(client, BASE + "/compile", ir)
    assert reply["status"] == "compiled"
    return reply["artifact"]


def registered(client, ir):
    artifact = compile_ir(client, ir)
    result = request(client, BASE + "/register", artifact)
    assert result["phase"] == "verified_static"
    return result["artifact_id"], artifact["sha256"]


def grant(service, *, name="reviewer", scope=SCOPE):
    register_agent(service.db, agent_id=name)
    issued = issue_grant(service.db, name, permissions=["memory.write"], banks=["projects"],
                         consent={"user_consent": True, "ccp_scopes": [scope | {"domains": ["WCD"]}]})
    return {"agent_id": name, "grant_id": issued["grant"]["id"], "agent_token": issued["agent_token"]}


def mint(client, auth, reference, action, payload, status=200):
    result = request(client, "/api/v1/write-permits",
                     {"operation": "policy." + action, "target_id": reference, "payload": payload},
                     status, headers=NODE | MnemosyneClient._permit_headers(auth))
    return (auth | result) if status == 200 else result


def run_step(client, auth, ref, sha, action, **extra):
    payload = {"sha256": sha, "confirmed": True, **({"choice_id": None} if action == "execute" else {}), **extra}
    p = mint(client, auth, ref, action, payload)
    result = request(client, f"{BASE}/artifacts/{ref}/{action}", payload,
                     headers=NODE | MnemosyneClient._permit_headers(p))
    return result, p


def count(service, table):
    with service.db.exclusive() as conn:
        return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


@pytest.mark.parametrize("host", ["dsh", "desktop"])
@pytest.mark.parametrize("kind", Kind.__args__)
def test_policy_object_compiles_inert_to_both_hosts(service, api, kind, host):
    before = count(service, "change_permits")
    artifact = compile_ir(api, fixture_ir(kind=kind, host=host))
    assert artifact["body"]["host_format"] == f"{host}.policy-review.v1"
    assert artifact["body"]["step_order"] == ["inspect", "finish"]
    verify = request(api, BASE + "/verify", artifact)
    assert verify["status"] == "verified_static" and verify["execution_completed"] is False
    assert count(service, "change_permits") == before
    assert count(service, "cognition_runs") == count(service, "execution_actions") == 0


@pytest.mark.parametrize("operation,kind", [
    ("root_rules.modify", "procedure"), ("authorization.write", "procedure"),
    ("permit.issue", "procedure"), ("hook.install", "hook"), ("shell.execute", "procedure"),
])
def test_verifier_rejects_out_of_scope_capabilities(api, operation, kind):
    artifact = compile_ir(api, fixture_ir(kind=kind, effect=checkpoint(operation=operation)))
    assert request(api, BASE + "/verify", artifact)["reason"] == "effect_operation_denied"


def test_verifier_rejects_undeclared_effect_cross_domain_and_forged_body(api):
    ir = fixture_ir(effect=checkpoint())
    ir["effect_manifest"] = []
    artifact = compile_ir(api, ir)
    assert request(api, BASE + "/verify", artifact)["reason"] == "effect_manifest_mismatch"
    artifact = compile_ir(api, fixture_ir(effect=checkpoint(domain="PCD")))
    assert request(api, BASE + "/verify", artifact)["reason"] == "work_to_personal_write_blocked"
    artifact = compile_ir(api, fixture_ir(effect=checkpoint()))
    artifact["body"]["step_order"].reverse()
    artifact["sha256"] = digest(artifact["body"])
    assert request(api, BASE + "/verify", artifact)["reason"] == "artifact_integrity"


def test_operation_default_off_and_static_available(service):
    with TestClient(create_app(service, access_token=SECRET), headers=NODE) as client:
        artifact = compile_ir(client, fixture_ir(effect=checkpoint()))
        assert request(client, BASE + "/verify", artifact)["status"] == "verified_static"
        assert request(client, BASE + "/register", artifact, 409)["detail"] == "wp07_operations_disabled"
    assert count(service, "execution_actions") == 0


def test_execution_requires_all_three_permits_and_reconciles_real_effect(service, api, monkeypatch):
    ref, sha = registered(api, fixture_ir(effect=checkpoint()))
    auth = grant(service)
    route = f"{BASE}/artifacts/{ref}"
    confirm = {"sha256": sha, "confirmed": True}
    payload = {**confirm, "conditions": ["human-reviewed"], "choice_id": None}
    assert "policy_stage" in mint(api, auth, ref, "execute", payload, 409)["detail"]["code"]
    assert request(api, route + "/approve", confirm, 428)["detail"]["code"] == "write_permit_required"
    mismatching = grant(service, name="other-reviewer", scope=SCOPE | {"subject": "user:other"})
    assert mint(api, mismatching, ref, "approve", confirm, 403)["detail"]["code"] == "grant_denied"
    out, _ = run_step(api, auth, ref, sha, "approve")
    assert out["phase"] == "approved"
    out, _ = run_step(api, auth, ref, sha, "deploy")
    assert out["phase"] == "deployed"
    assert count(service, "execution_actions") == 0
    bad = {**payload, "conditions": []}
    wrong = mint(api, auth, ref, "execute", bad)
    assert request(api, route + "/execute", bad, 409, headers=NODE | MnemosyneClient._permit_headers(wrong))["detail"]["code"] == "procedure_conditions_unmet"
    permit = mint(api, auth, ref, "execute", payload)
    real = governed_operations.execute

    def lost_response(*args, **kwargs):
        result = real(*args, **kwargs)
        if kwargs["operation"] == "policy.execute":
            assert result["phase"] == "executed"
            raise sqlite3.OperationalError("synthetic lost response after durable commit")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(governed_operations, "execute", lost_response)
        failure = request(api, route + "/execute", payload, 503, headers=NODE | MnemosyneClient._permit_headers(permit))
    assert failure["detail"]["code"] == "commit_unknown"
    # Reopen the service on the same isolated SQLite to verify independent recovery.
    restarted = Database(service.db.path)
    try:
        with TestClient(create_app(MemoryService(restarted, EventBus()), access_token=SECRET, wp07_operations=True),
                        headers=NODE) as peer:
            proof = peer.get(f'/api/v1/write-permits/{permit["permit_id"]}/receipt',
                             headers=NODE | MnemosyneClient._permit_headers(permit)).json()
            assert proof["status"] == "committed" and proof["receipt"]["summary"]["phase"] == "executed"
            replay = request(peer, route + "/execute", payload, headers=NODE | MnemosyneClient._permit_headers(permit))
            assert replay["write_permit"]["replayed"] is True
    finally:
        restarted.close()
    assert count(service, "execution_actions") == 1
    with service.db.exclusive() as conn:
        assert conn.execute("SELECT count(*) FROM cognition_runs WHERE id GLOB 'wpcp_*'").fetchone()[0] == 1


def test_reminder_restart_due_cancel_and_revoked_grant(service, api, monkeypatch):
    clock = datetime.now(timezone.utc)
    due = clock + timedelta(minutes=2)
    effect = checkpoint(operation="reminder.schedule", due_at=due.isoformat(),
                        expires_at=(due + timedelta(hours=1)).isoformat())
    auth = grant(service)
    refs = []
    for pid in ("reminder-trigger", "reminder-cancel", "reminder-revoke"):
        ref, sha = registered(api, fixture_ir(kind="reminder", policy_id=pid, effect=effect))
        for stage in ("approve", "deploy"):
            run_step(api, auth, ref, sha, stage)
        out, _ = run_step(api, auth, ref, sha, "execute", conditions=["human-reviewed"])
        refs.append(out["execution"]["effects"][0]["evidence_id"])
    actions_before = count(service, "execution_actions")
    cancelled = request(api, f"{BASE}/reminders/{refs[1]}/poll", {"bank_id": "projects", "cancel": True})
    assert cancelled["status"] == "cancelled"
    database = Database(service.db.path)
    try:
        with TestClient(create_app(MemoryService(database, EventBus()), access_token=SECRET, wp07_operations=True),
                        headers=NODE) as peer:
            monkeypatch.setattr(policy_http, "now", lambda: due + timedelta(seconds=1))
            endpoint = f"{BASE}/reminders/{refs[0]}/poll"
            first = request(peer, endpoint, {"bank_id": "projects"})
            assert first["status"] == "reminder_ready" and first["action_executed"] is False
            assert request(peer, endpoint, {"bank_id": "projects"}) == first
            assert request(peer, f"{BASE}/reminders/{refs[1]}/poll", {"bank_id": "projects"}) == cancelled
            revoke_grant(database, auth["agent_id"], reason="fixture revoke")
            assert request(peer, f"{BASE}/reminders/{refs[2]}/poll", {"bank_id": "projects"}, 403)["detail"] == "wp07_scope_denied"
    finally:
        database.close()
    assert count(service, "execution_actions") == actions_before


@pytest.mark.parametrize("propensity", [None, 0, -1, float("nan")])
def test_ope_requires_actual_propensity(propensity):
    row = {"available_actions": ["a", "b"], "behavior_policy": {"a": .5, "b": .5},
           "target_policy": {"a": .5, "b": .5}, "selected_action": "a", "reward": 1, "propensity": propensity}
    report = evaluate_policy([row] * 40)
    assert report["reason"] == "insufficient_propensity"
    assert "ips" not in report and "dr" not in report


def test_ope_without_overlap_emits_no_estimate():
    row = {"available_actions": ["a", "b"], "behavior_policy": {"a": 1., "b": 0.},
           "target_policy": {"a": .5, "b": .5}, "selected_action": "a", "reward": 1, "propensity": 1.}
    result = evaluate_policy([row] * 40)
    assert result["reason"] == "no_overlap"
    assert "ips" not in result and "dr" not in result


def test_evsi_stops_and_reframe_preserves_original_goal(api):
    artifact = compile_ir(api, fixture_ir())
    body = {"artifact": artifact, "state": ["original-scope"], "total_budget": 5,
            "options": [{"id": "finish", "cost": 1, "objectives": [1, 0], "adds": ["artifact-present"]}],
            "prior": {"finish": 1}, "opportunities": [{"id": "inspect", "channel": "uncertainty", "boundary": "thought",
                "cost": 1, "utility_cost": .5, "risk": 0, "novelty": 0, "goal_relevance": 1,
                "posteriors": [{"finish": 1}, {"finish": 1}], "signal_probabilities": [.5, .5]}],
            "propose_obstacles": ["format-ambiguity"]}
    first = request(api, BASE + "/planning/preview", body)
    assert first["plan"]["actions"] == ["finish"] and first["plan"]["goal"] == "preserve-goal"
    assert first["exploration"]["status"] == "nonpositive_evsi" and first["exploration"]["spent"] == 0
    assert first["reframe"]["requires_owner_decision"] and first["reframe"]["original"]["goal"] == "preserve-goal"
    body["spent"] = 5
    second = request(api, BASE + "/planning/preview", body)
    assert second["exploration"]["status"] == "budget_exhausted"


def test_work_choice_and_delayed_outcome_requires_trace_and_confirmed_effect(service, api):
    auth = grant(service)
    alternatives = {}
    for name in ("option-a", "option-b"):
        ref, sha = registered(api, fixture_ir(policy_id=name, effect=checkpoint()))
        alternatives[ref] = sha
        for stage in ("approve", "deploy"):
            run_step(api, auth, ref, sha, stage)
    weights = dict(zip(alternatives, [1, 3]))
    path = BASE + "/work/choice"
    args = {"bank_id": "projects", "experiment": "study", "decision_key": "decision-a",
            "weights": weights, "maturity_seconds": 60}
    choice = request(api, path, args)
    assert choice["propensity"] == weights[choice["selected_action"]] / 4
    assert request(api, path, args)["replayed"] is True
    credit = {"bank_id": "projects", "choice_id": choice["choice_id"]}
    assert request(api, BASE + "/work/credit", credit)["status"] == "feedback_not_mature"
    later = lambda: datetime.now(timezone.utc) + timedelta(minutes=2)
    assert attribute(service.db, bank="projects", choice_id=choice["choice_id"], clock=later)["status"] == "outcome_unknown"
    chosen = choice["selected_action"]
    result, _ = run_step(api, auth, chosen, alternatives[chosen], "execute",
                         conditions=["human-reviewed"], choice_id=choice["choice_id"])
    confirm = result["execution"]["effects"][0]["receipt_id"]
    assert request(api, f"/api/v1/cognition/executions/{confirm}/observe", {"outcome": "failure"})["ok"] is False
    final = attribute(service.db, bank="projects", choice_id=choice["choice_id"], clock=later)
    assert final["status"] == "credited" and final["receipt_count"] == final["request_evaluated"] == 1
    assert final["confidence_delta"] == 0
    assert attribute(service.db, bank="projects", choice_id=choice["choice_id"], clock=later)["replayed"]
    assert count(service, "experiences") == 1


@pytest.mark.parametrize("cut", ["before_commit", "after_commit"])
def test_process_exit_reconciles_without_duplicating_effect(service, api, cut):
    import json
    import subprocess
    import sys

    ref, sha = registered(api, fixture_ir(effect=checkpoint()))
    auth = grant(service)
    for stage in ("approve", "deploy"):
        run_step(api, auth, ref, sha, stage)
    payload = {"sha256": sha, "confirmed": True, "conditions": ["human-reviewed"], "choice_id": None}
    permit = mint(api, auth, ref, "execute", payload)
    program = """
import json, os, sys
from contextlib import contextmanager
from pathlib import Path
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.governance import write_permits as ledger
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.policy_deployment import transition

data = json.load(sys.stdin)
db = Database(Path(sys.argv[1]))
service = MemoryService(db, EventBus())
if sys.argv[2] == "before_commit":
    consume = ledger._consume
    def exit_after_effects(*args, **kwargs):
        consume(*args, **kwargs)
        os._exit(71)
    ledger._consume = exit_after_effects
transition(service, ledger.GrantCredentials(**data["auth"]),
           ledger.PermitCredentials(**data["permit"]), operation="policy.execute",
           ref=data["ref"], payload=data["payload"])
os._exit(72)
"""
    secret = {name: permit[name] for name in ("permit_id", "permit_token")}
    result = subprocess.run([sys.executable, "-B", "-c", program, str(service.db.path), cut],
                            input=json.dumps({"auth": auth, "permit": secret, "ref": ref, "payload": payload}),
                            text=True, encoding="utf-8", capture_output=True, timeout=30)
    assert result.returncode == (71 if cut == "before_commit" else 72), result.stderr
    headers = NODE | MnemosyneClient._permit_headers(permit)
    proof = api.get(f'/api/v1/write-permits/{permit["permit_id"]}/receipt', headers=headers).json()
    committed = cut == "after_commit"
    assert proof["status"] == ("committed" if committed else "not_consumed")
    assert count(service, "execution_actions") == int(committed)
    receipt = request(api, f"{BASE}/artifacts/{ref}/execute", payload, headers=headers)
    assert receipt["write_permit"]["replayed"] is committed
    assert count(service, "execution_actions") == 1


def test_offline_api_has_no_estimate_without_review(service, api):
    ref, sha = registered(api, fixture_ir(effect=checkpoint()))
    auth = grant(service)
    for stage in ("approve", "deploy"):
        run_step(api, auth, ref, sha, stage)
    reply = request(api, BASE + "/work/offline",
                    {"bank_id": "projects", "artifact_id": ref, "experiment": "fixture", "target": {"review": 1}})
    assert reply == {"status": "insufficient", "reason": "causal_review_required", "deploy_allowed": False}


def test_ir_rejects_nested_authority_fields(api):
    state = fixture_ir(effect=checkpoint())
    state["effect_manifest"][0]["grant"] = {"role": "admin"}
    result = request(api, BASE + "/compile", state, 422)
    assert any(row["type"] == "extra_forbidden" for row in result["detail"])
