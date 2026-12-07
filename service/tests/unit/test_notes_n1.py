"""N1 acceptance with real AccessContexts and disposable CCP/WP07 records."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from cognitive_memory.cognition import n1_http
from cognitive_memory.identity.grants import revoke_grant
from cognitive_memory.memory.banks import ensure_default_banks
from test_wp06_ccp import CONDITIONS, NODE, PCD, WCD, count, environment, grant, post


def need(name, gap, trend=0):
    return {"need": name, "state_gap": gap, "context_urgency": 1,
            "long_term_goal_weight": 1, "satisfaction_trend": trend}


def test_need_reranks_and_returns_to_foundations(environment):
    _, client, _ = environment
    route = "n1/need-urgency"
    rest = need("rest", 0.35)
    scores = [post(client, route, PCD | {"needs": [rest, need("long_term_goal", gap, trend)]})
              for gap, trend in [(0.95, -0.3), (0.65, 0.3), (0.35, 0.6), (0, 1)]]
    assert [r["priorities"][0]["need"] for r in scores] == ["long_term_goal", "rest", "rest", "rest"]
    assert scores[0]["priorities"][0]["critical"]
    assert scores[1]["priorities"][1]["urgency"] > scores[2]["priorities"][1]["urgency"]
    assert len(scores[3]["priorities"]) == 1
    for result in scores:
        assert result["kind"] == "hypothesis"
        assert result["origin_verified"] is result["execution_allowed"] is False
    post(client, route, WCD | {"needs": [rest]}, status=422)
    scored = post(client, route, WCD | {"needs": [need("work_blocker", 0.9)]})
    assert scored["priorities"][0]["critical"] and not scored["execution_allowed"]
    assert not post(client, "ccp/route", WCD | {
        "source": PCD, "operation": "write", "kind": "skip_permit",
    })["gate"]["allowed"]


def record_use(client, root, event, *, scope=PCD, expression="normal", supports=True, headers=NODE):
    return post(client, "expression", scope | {
        "event_id": event, "text": "Report for the observed interaction",
        "dependencies": [root["ref"]], "expression": expression,
        "observed_use": {"evidence_ref": root["ref"], "object_id": "stool",
                         "action": "hold", "outcome": "support_items", "supports": supports},
    }, headers)


def record_root(client, event, headers=NODE):
    return post(client, "preferences", PCD | {
        "event_id": event, "topic": "interaction", "value": f"User report {event}",
    }, headers)


def uses(client, *, scope=PCD, headers=NODE, min_roots=2):
    return post(client, "n1/affordances/project", scope | {
        "action": "hold", "outcome": "support_items", "min_roots": min_roots,
    }, headers)["affordances"]


def test_affordance_uses_independent_authorized_observations(environment):
    service, client, _ = environment
    _, reader = grant(service, "n1-reader", [PCD], write=False)
    first, second = [record_root(client, event) for event in ("first", "second")]
    record_use(client, first, "use1")
    record_use(client, first, "copied-use1")
    assert uses(client, headers=reader) == []
    use2 = record_use(client, second, "use2", expression="on_request")
    projections_before = count(service, "ccp_records")
    items = uses(client, headers=reader)
    assert len(items) == 1
    item = items[0]
    assert item["kind"] == "hypothesis" and item["origin_verified"] is item["execution_allowed"] is False
    assert item["independent_roots"] == 2
    assert {first["source_ref"], second["source_ref"], use2["source_ref"]} <= set(item["source_refs"])
    assert {"record_ref": use2["ref"], "source_ref": use2["source_ref"],
            "quote": "Report for the observed interaction"} in item["citations"]
    assert count(service, "ccp_records") == projections_before
    assert uses(client, min_roots=3) == []
    assert uses(client, scope=WCD) == []
    other_scope = deepcopy(PCD)
    other_scope["scope"]["context"]["mode"] = "focus"
    assert uses(client, scope=other_scope) == []
    post(client, "n1/affordances/project", other_scope | {
        "action": "hold", "outcome": "support_items",
    }, reader, 403)
    removal = post(client, "expression/withdraw", PCD | {"ref": second["ref"]})
    assert use2["ref"] in removal["impacted"]
    assert uses(client, headers=reader) == []
    revoke_grant(service.db, "n1-reader")
    post(client, "n1/affordances/project", PCD | {"action": "hold", "outcome": "support_items"}, reader, 403)


def test_hidden_counter_and_source_grant_revocation(environment):
    service, client, _ = environment
    _, writer = grant(service, "n1-writer", [PCD])
    a, b = record_root(client, "root-a"), record_root(client, "root-b", writer)
    record_use(client, a, "use-a")
    record_use(client, b, "use-b")
    assert len(uses(client)) == 1
    denied = record_use(client, a, "contrary", expression="withhold", supports=False)
    assert uses(client) == []
    post(client, "expression/withdraw", PCD | {"ref": denied["ref"]})
    assert len(uses(client)) == 1
    revoke_grant(service.db, "n1-writer")
    assert uses(client) == []


def test_deleted_observation_immediately_removes_derived_affordance(environment):
    service, client, _ = environment
    a, b = [record_root(client, event) for event in ("deleted-root", "retained-root")]
    record_use(client, a, "use-a")
    record_use(client, b, "use-b")
    assert len(uses(client)) == 1
    with service.db.transaction() as conn:
        conn.execute("DELETE FROM observations WHERE id=?", (a["source_ref"],))
    assert uses(client) == []


@pytest.fixture
def procedure(environment, monkeypatch):
    service, client, _ = environment
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(n1_http, "_now", lambda: now)
    work = deepcopy(WCD)
    work["scope"]["bank_id"] = "projects"
    work["scope"]["context"]["scene"] = "review"
    ensure_default_banks(service.db)
    client.app.state.wp07_operations = True
    ir = {"policy_id": "n1-static", "policy_version": "v1", "host": "desktop",
          "kind": "procedure", "subject": work["scope"]["subject"], "bank_id": "projects",
          "task_id": work["task_id"], "scene": "review", "domain": "WCD", "goal": "inspect",
          "success_criteria": ["report"], "valid_until": (now + timedelta(days=1)).isoformat(),
          "steps": [{"step_id": "inspect"}, {"step_id": "report", "needs": ["inspect"]}]}
    artifact = post(client, "wp07/compile", ir)["artifact"]
    registration = post(client, "wp07/register", artifact)
    return service, client, work, {
        "operation": "procedure.preview", "risk": "low", "review": "clear",
        "familiarity": 0.95, "procedure_ref": registration["artifact_id"],
    }


def test_familiar_static_procedure_and_existing_unverified_handoff(procedure):
    service, client, work, signals = procedure
    _, reader = grant(service, "n1-work-reader", [work], write=False)
    fast = post(client, "n1/dual-system/route", work | signals, reader)
    assert fast["route"] == "Fast" and fast["procedure_steps"] == ["inspect", "report"]
    assert fast["salient_checkpoints"] == [] and not fast["execution_allowed"]
    post(client, "ccp/handoff", work | {
        "event_id": "pending", "conditions": CONDITIONS, "artifact_version": "v1",
        "decisions": ["Review report"], "unverified_items": ["The unresolved check"],
    })
    slow = post(client, "n1/dual-system/route", work | signals, reader)
    assert slow["route"] == "Slow" and slow["procedure_steps"] is None
    assert "resolve_review" in {item["code"] for item in slow["salient_checkpoints"]}


def test_procedure_is_bound_to_domain_context_and_validity(procedure, monkeypatch):
    service, client, work, signals = procedure
    _, reader = grant(service, "n1-pcd-reader", [PCD], write=False)
    for request in (PCD, work | {"scope": work["scope"] | {"context": work["scope"]["context"] | {"mode": "other"}}}):
        headers = reader if request == PCD else NODE
        result = post(client, "n1/dual-system/route", request | signals, headers)
        assert (result["route"], result["procedure_steps"]) == ("Slow", None)
    tomorrow = n1_http._now() + timedelta(days=1)
    monkeypatch.setattr(n1_http, "_now", lambda: tomorrow)
    assert post(client, "n1/dual-system/route", work | signals)["route"] == "Slow"


@pytest.mark.parametrize("operation", [
    "deploy", "delete", "transfer", "run", "unknown", "permit.consume", "procedure.preview",
    "external.send", "network.fetch", "database.write", "export", "policy.execute",
])
def test_high_risk_never_routes_fast(procedure, operation):
    _, client, work, signals = procedure
    result = post(client, "n1/dual-system/route", work | signals | {"operation": operation, "risk": "high"})
    assert result["route"] == "Slow" and result["evidence_path"] == "MCRE/ECR"
    assert result["procedure_steps"] is None and not result["execution_allowed"]
    assert "confirm_risk_and_permit" in {item["code"] for item in result["salient_checkpoints"]}
    assert all(item["required"] and not item["confirmed"] for item in result["salient_checkpoints"])


@pytest.mark.parametrize(("change", "checkpoint"), [
    ({"familiarity": .79}, "validate_task_familiarity"),
    ({"review": "NeedsReview"}, "resolve_review"),
    ({"review": "unknown"}, "resolve_review"),
    ({"scene": "desktop_chat"}, "verify_domain_and_scope"),
    ({"target_domain": "PCD"}, "verify_domain_and_scope"),
    ({"habitual_review": True}, "confirm_habit_sensitive_step"),
    ({"database_operation": "not-applicable"}, "invalid"),
    ({"operation": "delete", "risk": "low"}, "confirm_risk_and_permit"),
    ({"procedure_ref": "caller-invented"}, "verify_static_procedure"),
])
def test_other_slow_signals(procedure, change, checkpoint):
    _, client, work, signals = procedure
    if checkpoint == "invalid":
        post(client, "n1/dual-system/route", work | signals | change, status=422)
        return
    result = post(client, "n1/dual-system/route", work | signals | change)
    assert result["route"] == "Slow" and result["procedure_steps"] is None
    assert checkpoint in {item["code"] for item in result["salient_checkpoints"]}
