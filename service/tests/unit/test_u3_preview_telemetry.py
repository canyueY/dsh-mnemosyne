"""WP05/WP08 acceptance on temporary banks and bounded real request windows."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from cognitive_memory.api.app import create_app
from cognitive_memory.cognition import u3_http
from cognitive_memory.cognition.change_detect import classify_series
from cognitive_memory.cognition.learning_preview import preview_learning
from cognitive_memory.cognition.lifecycle_preview import preview_lifecycle
from cognitive_memory.cognition.preview_queue import PreviewQueue
from cognitive_memory.cognition.runtime_control import Resources
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.storage.db import Database

ROOT = "/api/v1/cognition/u3"
HEADERS = {"Authorization": "Bearer u3-secret-never-log"}


@pytest.fixture
def service(tmp_path):
    db = Database(tmp_path / "u3.sqlite")
    from cognitive_memory.memory.banks import ensure_default_banks
    candidate = MemoryService(db, EventBus())
    ensure_default_banks(db)
    yield candidate
    db.close()


def seed(service, count=1, memory=None):
    now = datetime.now(timezone.utc).isoformat()
    with service.db.transaction() as conn:
        for i in range(count):
            claim = f"clm_{i:04d}"
            conn.execute(
                """INSERT INTO claims(id,bank_id,ast_version,ast_json,normalized_hash,lifecycle,
                   source_memory_id,created_at,updated_at) VALUES(?,'personal','v1','{}',?,'active',?,?,?)""",
                (claim, claim, memory, now, now),
            )
            for j, role in enumerate(("support", "support", "counter")):
                eid = f"evd_{i:04d}_{j}"
                root = f"root_{j}"
                conn.execute(
                    """INSERT INTO evidences(id,bank_id,source_type,fingerprint,root_source_id,created_at,updated_at)
                       VALUES(?,'personal','observation',?,?,?,?)""", (eid, eid, root, now, now),
                )
                conn.execute(
                    "INSERT INTO claim_evidence(id,claim_id,evidence_ref,role,created_at) VALUES(?,?,?,?,?)",
                    (eid, claim, eid, role, now),
                )


def test_replay_pages_keep_every_counter_and_correction_is_independent(service):
    seed(service, count=37)
    count = 0
    cursor = ""
    while cursor is not None:
        page = preview_learning(service.db, "personal", after=cursor, limit=4)
        assert page["counter_evidence"] == {"covered": page["evaluated_claims"], "evaluated": page["evaluated_claims"], "complete": True}
        assert all(row["groups"][0]["counter"] for row in page["candidates"])
        count += page["evaluated_claims"]
        cursor = page["next_cursor"]
    assert count == 37
    with TestClient(create_app(service, access_token=HEADERS["Authorization"][7:])) as client:
        reply = client.post(f"{ROOT}/correction/preview", headers=HEADERS,
                            json={"bank_id": "personal", "claim_id": "clm_0000", "explicit": True})
        assert reply.json()["reason"] == "explicit_correction"
        assert reply.json()["confidence_delta"] == 0
        assert reply.json()["surprise"] is None
        assert client.post(f"{ROOT}/operations/enqueue", headers=HEADERS,
                           json={"bank_id": "personal"}).status_code == 409
    with service.db.exclusive() as conn:
        assert conn.execute("SELECT count(*) FROM tasks WHERE task_type='u3.preview'").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM claims WHERE verification_status='unverified'").fetchone()[0] == 37


def test_unavailable_counter_invalidates_entire_candidate(service):
    seed(service)
    with service.db.transaction() as conn:
        conn.execute("UPDATE evidences SET validation_state='revoked' WHERE id='evd_0000_2'")
    page = preview_learning(service.db, "personal")
    assert page["candidates"][0]["state"] == "DEFER"
    assert page["candidates"][0]["groups"] == []
    assert page["counter_evidence"] == {"covered": 0, "evaluated": 1, "complete": False}


@pytest.mark.parametrize("values,contexts,expected", [
    (list(range(9)), ["work"] * 9, "gradual_drift"),
    ([1, 3, 1, 3, 1, 3], ["work"] * 6, "periodic"),
    ([1, 1, 1, 1, 1, 9], ["work"] * 5 + ["home"], "context_switch"),
])
def test_change_signal_stays_candidate(values, contexts, expected):
    result = classify_series([{"value": value, "context": context} for value, context in zip(values, contexts)])
    assert result == {"signal": expected, "evaluated": len(values), "structural_change": False}


def test_lifecycle_preview_protects_claim_and_compensates_only_changed_axis(service):
    old = (datetime.now(timezone.utc) - timedelta(days=210)).isoformat()
    memory = service.propose_memory(MemoryProposeIn(content="synthetic",
        metadata={"shallow_memory": {"captured_at": old, "stage": "impression"}}))
    seed(service, memory=memory.id)
    report = preview_lifecycle(service, "personal", [{"memory_id": memory.id, "action": "archive"}])
    assert report["blocked"] == 1 and report["items"][0]["blocked"] == ["claim"]
    report = preview_lifecycle(service, "personal", [{"memory_id": memory.id, "action": "suppress"}])
    item = report["items"][0]
    assert {key for key in item["before"] if item["before"][key] != item["after"][key]} == {"expression"}
    assert item["compensation"]["expected_version"] == memory.version + 1
    assert {**item["after"], **item["compensation"]["restore_axes"]} == item["before"]
    assert service.get_memory(memory.id)["version"] == memory.version


def test_persistent_queue_fifo_expiry_stop_and_recovery(service):
    clock = [datetime.now(timezone.utc)]
    q = PreviewQueue(service.db, clock=lambda: clock[0])
    first = q.enqueue("personal", cursor="first")
    assert q.enqueue("personal", cursor="first")["deduplicated"]
    clock[0] += timedelta(seconds=1)
    second = q.enqueue("personal", cursor="second")
    lease, _, _, _ = q.take(ttl=1)
    assert lease.task_id == first["task_id"]
    clock[0] += timedelta(seconds=2)
    restarted = PreviewQueue(service.db, clock=lambda: clock[0])
    lease2, _, _, reconciled = restarted.take()
    assert reconciled == 1 and lease2.task_id == second["task_id"]
    assert q.finish(lease) == "interrupted"
    assert q.finish(lease2) == "circuit_open"
    assert restarted.take()[2] == "circuit_open"
    clock[0] += timedelta(seconds=11)
    latest, _, reason, _ = restarted.take()
    assert reason == "circuit_recovered"
    q.set_stopped(True)
    assert restarted.finish(latest, counts={"evaluated": 0, "covered": 0, "counter_total": 0}) == "interrupted"
    assert restarted.take()[2] == "manual_stop"
    q.set_stopped(False)
    assert restarted.take()[0] is not None


def test_real_http_metrics_redaction_and_missing_telemetry(service):
    app = create_app(service, access_token=HEADERS["Authorization"][7:], u3_observability=True)
    with TestClient(app) as client:
        assert "missing_or_stale" == client.get(f"{ROOT}/operations", headers=HEADERS).json()["quota"]["status"]
        ids = []
        for status, auth in ((200, HEADERS), (401, {}), (200, HEADERS)):
            response = client.get("/api/v1/health", headers={**auth, "X-Request-Id": "CLIENT-SENSITIVE",
                                                            "X-Mnemosyne-Tool-Run": "f" * 32})
            assert response.status_code == status
            ids.append(response.headers["X-Mnemosyne-Trace-Id"])
        quota = client.get(f"{ROOT}/operations", headers=HEADERS).json()["quota"]
        assert quota["foreground_evaluated"] == 3
        assert quota["failures"] == 1 and quota["foreground_p95_ms"] > 0
        receipt = client.post(f"{ROOT}/operations/costs", headers=HEADERS,
                              json={"request_id": ids[0], "tokens": 12, "human_reviews": 1, "rework_ms": 7,
                                    "benefit": 10, "cost": 2, "safety_passed": False}).json()
        assert receipt["net_benefit"] is None and receipt["device_ms"] > 0
    with service.db.exclusive() as conn:
        rows = conn.execute("SELECT metadata_json FROM usage_ledger_entries WHERE provider='u3_runtime'").fetchall()
    raw = "\n".join(row[0] for row in rows)
    assert all(secret not in raw for secret in ("CLIENT-SENSITIVE", "u3-secret-never-log", "f"*32))
    traced = [json.loads(row[0])["trace"] for row in rows]
    tool = [row for row in traced if row["request_id"] in ids]
    assert len({row["run_id"] for row in tool}) == 1
    assert sum(row["successful"] for row in tool) == 2
    assert sum(row["evaluated"] for row in tool) == 3


def test_maintenance_is_preempted_by_foreground_request_with_latency_receipt(service, monkeypatch):
    app = create_app(service, access_token=HEADERS["Authorization"][7:], u3_observability=True)
    app.state.u3_telemetry.sampler = lambda *_: (None, Resources(5, 5, 5))
    entered = Event()

    def probe(*_, interrupted, deadline):
        entered.set()
        while monotonic() < deadline and not interrupted():
            sleep(.01)
        return None

    monkeypatch.setattr(u3_http, "run_isolated_probe", probe)
    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/api/v1/health", headers=HEADERS).is_success
        assert client.post(f"{ROOT}/operations/enqueue", headers=HEADERS, json={"bank_id": "personal"}).is_success
        with ThreadPoolExecutor(max_workers=9) as pool:
            run = pool.submit(client.post, f"{ROOT}/operations/run", headers=HEADERS)
            assert entered.wait(3)
            futures = [pool.submit(client.get, "/api/v1/health", headers=HEADERS) for _ in range(24)]
            assert all(task.result(4).is_success for task in futures)
            assert run.result(4).json()["state"] == "interrupted"
        quota = client.get(f"{ROOT}/operations", headers=HEADERS).json()["quota"]
        assert quota["foreground_evaluated"] == 29
        assert quota["foreground_p95_ms"] < 1000
        print(f"foreground requests={quota['foreground_evaluated']} p95_ms={quota['foreground_p95_ms']:.2f}")


def test_schema_all_four_routes_are_preview_only(service):
    from cognitive_memory.cognition.learning_preview import preview_schema
    seed(service)
    stamp = datetime.now(timezone.utc).isoformat()
    with service.db.transaction() as conn:
        conn.execute("DELETE FROM claim_evidence WHERE role='counter'")
        conn.execute("""INSERT INTO cognitive_schemas(id,name,state,payload_json,created_at,updated_at)
                        VALUES ('sch_u3','test','ACTIVE',?,?,?)""",
                     (json.dumps({"bank_id": "personal"}), stamp, stamp))
    cases = [
        (None, True, False, (), "CREATE"),
        ("sch_u3", False, True, (), "UPDATE"),
        ("sch_u3", False, False, ("preserve disjoint scopes",), "MERGE"),
        ("sch_u3", False, False, (), "DEFER"),
    ]
    for target, novel, changed, losses, expected in cases:
        result = preview_schema(service.db, "personal", "clm_0000", target=target, novel=novel,
                                entity_compatible=True, time_compatible=True,
                                applicability_changed=changed, loss_notes=losses)
        assert result["route"] == expected
        assert result["status"] == "proposed" and result["approval_required"]
    with service.db.exclusive() as conn:
        assert conn.execute("SELECT version FROM cognitive_schemas WHERE id='sch_u3'").fetchone()[0] == 1


def test_prediction_gate_reads_sealed_record_and_bound_observation(service):
    registered = datetime.now(timezone.utc)
    from cognitive_memory.cognition.learning_preview import preview_prediction_error
    from cognitive_memory.prediction.loop import register_prediction
    prediction = register_prediction({"prediction_id": "p-test", "probability": .9,
                                      "metric": "absolute", "calibration_version": "fixture"}, now=registered)
    with service.db.transaction() as conn:
        conn.execute("INSERT INTO cognition_predictions(id,bank_id,body_json,created_at) VALUES(?,?,?,?)",
                     ("p-test", "personal", json.dumps(prediction), registered.isoformat()))
        for i, value in enumerate((False, True)):
            metadata = {"bank_id": "personal", "prediction_outcome": {"prediction_id": "p-test", "value": value}}
            conn.execute("""INSERT INTO observations(id,source_kind,content,occurred_at,created_at,metadata_json)
                            VALUES(?, 'user', 'synthetic', ?, ?, ?)""",
                         (f"obs_{i}", (registered + timedelta(seconds=1)).isoformat(),
                          registered.isoformat(), json.dumps(metadata)))
    severe = preview_prediction_error(service.db, "personal", "p-test", "obs_0")
    ordinary = preview_prediction_error(service.db, "personal", "p-test", "obs_1")
    assert (severe["status"], ordinary["status"]) == ("NeedsReview", "DEFER")
    assert severe["confidence_delta"] == ordinary["confidence_delta"] == 0


def test_real_isolated_worker_completes_read_only(service, monkeypatch):
    import os
    from pathlib import Path

    seed(service)
    src = str(Path(__file__).resolve().parents[2] / "src")
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(filter(None, (src, os.environ.get("PYTHONPATH")))))
    app = create_app(service, access_token=HEADERS["Authorization"][7:], u3_observability=True)
    app.state.u3_telemetry.sampler = lambda *_: (None, Resources(5, 5, 5))
    with TestClient(app) as client:
        for _ in range(5):
            assert client.get("/api/v1/health", headers=HEADERS).is_success
        queued = client.post(f"{ROOT}/operations/enqueue", headers=HEADERS, json={"bank_id": "personal"})
        assert queued.is_success
        run = client.post(f"{ROOT}/operations/run", headers=HEADERS).json()
        assert run["state"] == "completed", run
        assert run["receipt"] == {"evaluated": 1, "covered": 1, "counter_total": 1}
    with service.db.exclusive() as conn:
        rows = conn.execute("SELECT metadata_json FROM usage_ledger_entries WHERE provider='u3_runtime'").fetchall()
        assert conn.execute("SELECT verification_status FROM claims").fetchone()[0] == "unverified"
    assert any(json.loads(row[0])["trace"]["stage"] == "maintenance" for row in rows)


def test_sample_actual_hardware(service):
    pytest.importorskip("psutil")
    from cognitive_memory.tracing.runtime_telemetry import _hardware
    baseline, _ = _hardware(service.db.path, None)
    assert baseline is not None
    sleep(.1)
    _, pressure = _hardware(service.db.path, baseline)
    assert pressure is not None
    assert min(pressure.cpu, pressure.memory, pressure.disk) >= 0
    print(f"measured host pressure cpu={pressure.cpu} memory={pressure.memory} disk={pressure.disk}")


def test_preview_rejects_revoked_axes_and_keeps_plan_dependency(service):
    now = datetime.now(timezone.utc).isoformat()
    old = (datetime.now(timezone.utc) - timedelta(days=204)).isoformat()
    memory = service.propose_memory(MemoryProposeIn(content="scope fixture", metadata={
        "shallow_memory": {"captured_at": old, "stage": "impression"},
    }))
    with service.db.transaction() as conn:
        conn.execute("""INSERT INTO goals(id,title,status,bank_id,created_at,updated_at)
                        VALUES ('goal-test','fixture','active','personal',?,?)""", (now, now))
        conn.execute("""INSERT INTO goal_plans(id,goal_id,title,status,depends_on_json,created_at)
                        VALUES ('plan-test','goal-test','fixture','draft',?,?)""", (json.dumps([memory.id]), now))
    plan = preview_lifecycle(service, "personal", [{"memory_id": memory.id, "action": "archive"}])
    assert plan["items"][0]["blocked"] == ["plan"]
    with pytest.raises(ValueError, match="restore_requires_reversible_axis"):
        preview_lifecycle(service, "personal", [{"memory_id": memory.id, "action": "restore", "axis": "access"}])
    service.forget_memory(memory.id)
    plan = preview_lifecycle(service, "personal", [{"memory_id": memory.id, "action": "suppress"}])
    assert plan["items"][0]["before"]["existence"] == "withdrawn"
    assert plan["items"][0]["before"] == plan["items"][0]["after"]


def test_queue_enqueues_a_new_revision_and_ignores_unowned_dispatcher_status(service):
    from cognitive_memory.jobs.dispatcher import BackgroundRuntime
    seed(service)
    queue = PreviewQueue(service.db)
    initial = queue.enqueue("personal")
    stamp = datetime.now(timezone.utc).isoformat()
    with service.db.transaction() as conn:
        conn.execute("UPDATE claims SET version=version+1 WHERE id='clm_0000'")
        conn.execute("""INSERT INTO tasks(id,task_type,status,created_at,updated_at)
                        VALUES('u3-unowned','u3.preview','pending',?,?)""", (stamp, stamp))
    current = queue.enqueue("personal")
    assert initial["task_id"] != current["task_id"]
    assert BackgroundRuntime(service.db, EventBus(), service).run_tasks_once() == 0


def test_read_only_probes_are_hard_stopped_on_deadline(service):
    from cognitive_memory.cognition.maintenance_sandbox import run_isolated_probe
    assert run_isolated_probe(service.db.path, {"bank": "personal", "cursor": "", "limit": 1},
                              interrupted=lambda: False, deadline=monotonic() + .05) is None
