import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from threading import Event

import pytest

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.cognition.conflict_governance import ConflictGovernance
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.fault.inject import inject_verified_without_evidence
from cognitive_memory.governance.capability_gate import set_capability_level
from cognitive_memory.identity.grants import (
    AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant,
)
from cognitive_memory.storage.db import Database
from test_governed_write_permits import NODE, client, headers, mint, receipt
from test_consolidation_round import service


def sponsor(db, *banks, name="synthetic-sponsor"):
    register_agent(db, agent_id=name)
    packet = issue_grant(db, name, banks=list(banks), permissions=["memory.admin", "memory.read", "memory.write"])
    return dict(agent_id=name, grant_id=packet["grant"]["id"], agent_token=packet["agent_token"])


def signed(c, g, operation, target, suffix, payload=None, body=None, extra=None):
    p = mint(c, g, operation, target, payload)
    args = {"headers": headers(p) | (extra or {})}
    if body is not None:
        args["json"] = body
    response = c.post("/api/v1/" + suffix, **args)
    assert response.status_code == 200, response.text
    assert response.json().get("write_permit"), response.text
    return p, response.json()


def claim(service, suffix, bank="personal"):
    return ClaimStore(service.db).propose_from_text("我喜欢合成" + suffix, bank_id=bank)["claim_id"]


def stores(service, bank="personal"):
    return service.propose_memory(MemoryProposeIn(content="合成记忆", bank_id=bank)).id


def test_scoped_derivation_schema_and_claim(service):
    c, g = client(service), sponsor(service.db, "personal", "projects")
    original = claim(service, "苹果")
    others = {"parts": ["我喜欢合成橙子", "我喜欢合成梨"]}
    _, split = signed(c, g, "claim.split", original, f"claims/{original}/split", others, others)
    ids = [part["claim_id"] for part in split["parts"]]
    assert len(ids) == 2 and all(ClaimStore(service.db).get(i)["bank_id"] == "personal" for i in ids)
    target = claim(service, "葡萄")
    params = {"target_id": target, "move_evidence": False}
    signed(c, g, "claim.merge", ids[0], f"claims/{ids[0]}/merge", params, params)
    params = {"target_id": target}
    signed(c, g, "claim.redirect", ids[1], f"claims/{ids[1]}/redirect", params, params)
    foreign = claim(service, "西瓜", "projects")
    denied = c.post("/api/v1/write-permits", headers=headers(g), json={
        "operation": "claim.merge", "target_id": foreign, "payload": {"target_id": target},
    })
    assert denied.status_code == 403
    parent = service.store_cognitive_schema({"name": "合成父图式", "bank_id": "projects"})
    child_specs = [{"name": "合成甲"}, {"name": "合成乙"}]
    draft = c.post(f"/api/v1/schemas/{parent}/split", headers=NODE, json={"child_specs": child_specs}).json()
    plan = draft["change_plan_id"]
    set_capability_level(service.db, "SCHEMA_MUTATION", level="CONTROLLED", enabled=True)
    _, split = signed(c, g, "schema.apply", plan, f"schemas/plans/{plan}/apply", body={"confirm": True})
    children = [row["id"] for row in split["children"]]
    assert len(children) == 2 and all(service.get_cognitive_schema(i)["bank_id"] == "projects" for i in children)
    draft = c.post("/api/v1/schemas/merge", headers=NODE, json={"schema_ids": children, "name": "合成合并"}).json()
    plan = draft["change_plan_id"]
    _, merged = signed(c, g, "schema.apply", plan, f"schemas/plans/{plan}/apply", body={"confirm": True})
    assert service.get_cognitive_schema(merged["merged_id"])["bank_id"] == "projects"
    assert service.get_cognitive_schema(merged["merged_id"])["name"] == "合成合并"


def cross_plan(service):
    marker = "obs_synthetic_cross_bank"
    source = service.propose_memory(MemoryProposeIn(content="合成源", bank_id="personal", source_ids=[marker])).id
    copy = service.propose_memory(MemoryProposeIn(content="合成副本", type="working", bank_id="projects",
                                                  metadata={"from_observation": marker})).id
    plan = service.store_change_plan({
        "change_type": "INVALIDATE", "confidence": .9, "risk_level": "medium",
        "target_memory_ids": [source], "execution_status": "proposed",
        "expected_changes": {"sandbox": {"ok": True, "rollback_plan": "restore"}},
    })
    return source, copy, plan


def test_cross_bank_cascade_all_grants_required_and_rolled_back(service):
    source, copy, plan = cross_plan(service)
    c = client(service)
    limited = sponsor(service.db, "personal", name="limited")
    denied = c.post("/api/v1/write-permits", headers=headers(limited),
                    json={"operation": "change_plan.apply", "target_id": plan})
    assert denied.status_code == 403, denied.text
    g = sponsor(service.db, "personal", "projects")
    key, applied = signed(c, g, "change_plan.apply", plan, f"changes/plans/{plan}/apply", body={"confirm": True})
    proof = applied["write_permit"]["receipt"]
    assert proof["authority"]["banks"] == ["personal", "projects"]
    assert proof["compensation"]["copies"] == [{"id": copy, "version": 2, "status": "candidate"}]
    assert all(service.get_memory(ref)["status"] == "invalidated" for ref in (source, copy))
    signed(c, g, "change_plan.rollback", plan, f"changes/plans/{plan}/rollback")
    assert all(service.get_memory(ref)["status"] == "candidate" for ref in (source, copy))
    assert receipt(c, key).json()["status"] == "committed"


def test_conflict_merge_inherits_bank_and_rolls_back_derived_object(service):
    c, g = client(service), sponsor(service.db, "projects")
    a, b = stores(service, "projects"), stores(service, "projects")
    relation = service.link_memories(from_id=a, to_id=b, relation="contradicts")
    ConflictGovernance(service).sync_from_relations()
    foreign = service.link_memories(from_id=stores(service), to_id=stores(service), relation="contradicts")
    ref = f"cf_{relation['id']}"
    body = {"scheme": "merge", "merged_content": "合成说明"}
    _, result = signed(c, g, "conflict.commit", ref, f"conflicts/{ref}/commit", body, body | {"confirm": True})
    derived = next(item["id"] for item in result["applied"] if item["op"] == "create_derived")
    assert service.get_memory(derived)["bank_id"] == "projects"
    assert service.db.connect().execute("SELECT 1 FROM conflict_cases WHERE relation_id=?",
                                       (foreign["id"],)).fetchone() is None
    signed(c, g, "conflict.rollback", ref, f"conflicts/{ref}/rollback", body={"confirm": True})
    assert service.get_memory(derived)["status"] == "invalidated"
    assert service.get_relation(relation["id"])["relation"] == "contradicts"


def test_grant_rotation_replay_and_revoke_no_secret_in_ledger(service):
    c, g = client(service), sponsor(service.db, "personal", "projects")
    target = "synthetic-target"
    register_agent(service.db, agent_id=target)
    path = f"/api/v1/agents/{target}/grants"
    body = {"banks": ["personal", "projects"], "permissions": ["memory.read"]}
    assert c.post(path, headers=NODE, json=body).status_code == 428
    for other in ("grant.revoke", "grant.issue"):
        denied = c.post("/api/v1/write-permits", headers=headers(g),
                        json={"operation": other, "target_id": g["agent_id"], "payload": body if other.endswith("issue") else {}})
        assert denied.status_code == 403
    _, initial = signed(c, g, "grant.issue", target, path.removeprefix("/api/v1/"), body, body)
    old_token = initial["agent_token"]
    assert authenticate_agent(service.db, target, old_token).id == initial["grant"]["id"]
    from cognitive_memory.sdk.client import MnemosyneClient
    sdk = MnemosyneClient("http://testserver", "isolated-test-node", session=c)
    p = g | sdk.issue_write_permit(g, "grant.issue", target, body)
    rotated = sdk.write_agent_grant(target, body, permit=p)
    replay = c.post(path, headers=headers(p), json=body).json()
    assert "agent_token" not in replay and replay["grant_id"] == rotated["grant"]["id"]
    assert replay["write_permit"]["replayed"]
    readback = receipt(c, p).text
    assert rotated["agent_token"] not in readback
    with pytest.raises(AgentAccessError):
        authenticate_agent(service.db, target, old_token)
    permit = g | sdk.issue_write_permit(g, "grant.revoke", target, {"reason": "隔离撤权"})
    assert sdk.revoke_agent_grant(target, reason="隔离撤权", permit=permit)["write_permit"]["status"] == "committed"
    with pytest.raises(AgentAccessError):
        authenticate_agent(service.db, target, rotated["agent_token"])


PUBLISHER = {"X-Meta-Role": "publisher"}


def validated_snapshot(service, c, g):
    memory = stores(service)
    data = {"kind": "memory", "bank_id": "personal", "items": [{"id": memory}]}
    _, draft = signed(c, g, "snapshot.build", "personal:memory", "snapshots/build", data, data, PUBLISHER)
    ref = draft["snapshot"]["id"]
    signed(c, g, "snapshot.validate", ref, f"snapshots/{ref}/validate", extra=PUBLISHER)
    return ref


def test_snapshot_manifest_head_replay_rollback_and_meta_revocation(service):
    c, g = client(service), sponsor(service.db, "personal", "@node")
    first = validated_snapshot(service, c, g)
    signed(c, g, "snapshot.publish", first, f"snapshots/{first}/publish", extra=PUBLISHER)
    second = validated_snapshot(service, c, g)
    signed(c, g, "snapshot.publish", second, f"snapshots/{second}/publish", extra=PUBLISHER)
    signed(c, g, "snapshot.rollback", second, f"snapshots/{second}/rollback", extra=PUBLISHER)
    assert c.get("/api/v1/snapshots/current", headers=NODE).json()["memory"]["id"] == first
    third = validated_snapshot(service, c, g)
    assert c.get(f"/api/v1/snapshots/{third}", headers=NODE).json()["snapshot"]["generation"] == 3
    signed(c, g, "meta.revoke", "synthetic-revoked",
           "metacog/revoke", {"reason": "撤回"}, {"actor_id": "synthetic-revoked", "reason": "撤回"}, PUBLISHER)
    other = sponsor(service.db, "personal", name="synthetic-revoked")
    p = mint(c, other, "snapshot.publish", third)
    denied = c.post(f"/api/v1/snapshots/{third}/publish", headers=headers(p) | PUBLISHER)
    assert denied.status_code == 403 and denied.json()["detail"]["code"] == "actor_revoked"


def diagnosed_claim(service, c):
    ref = claim(service, "风")
    inject_verified_without_evidence(service.db, claim_id=ref)
    return ref


def test_repair_pipeline_and_proposal_apply_have_distinct_effects(service):
    c, g = client(service), sponsor(service.db, "personal")
    ref = diagnosed_claim(service, c)
    diagnosis = c.post("/api/v1/fault/pipeline", headers=NODE, json={"claim_id": ref}).json()
    body = {"fault_id": diagnosis["fault_id"], "sandbox": {"ok": True}, "rollback": {"mode": "synthetic"}}
    draft = c.post("/api/v1/repair-proposals", headers=NODE, json=body).json()["proposal"]["id"]
    _, recorded = signed(c, g, "repair.apply", draft, f"repair-proposals/{draft}/apply", body={"confirm": True})
    assert recorded["proposal"]["status"] == "applied"
    assert ClaimStore(service.db).get(ref)["verification_status"] == "verified"
    data = {"claim_id": ref, "apply_tombstone_repair": True, "run_regression": True}
    _, repaired = signed(c, g, "fault.repair", ref, "fault/pipeline", {"run_regression": True}, data)
    assert repaired["fault"]["status"] == "validated"
    assert ClaimStore(service.db).get(ref)["verification_status"] == "unverified"

def prepared_write(service, c, g, batch):
    if batch == "derived":
        _, _, ref = cross_plan(service)
        return "change_plan.apply", ref, f"changes/plans/{ref}/apply", {}, {"confirm": True}, {}
    if batch == "grant":
        ref = "synthetic-crash-recipient"
        register_agent(service.db, agent_id=ref)
        body = {"permissions": ["memory.read"], "banks": ["personal"]}
        return "grant.issue", ref, f"agents/{ref}/grants", body, body, {}
    if batch == "snapshot":
        ref = validated_snapshot(service, c, g)
        return "snapshot.publish", ref, f"snapshots/{ref}/publish", {}, None, PUBLISHER
    ref = diagnosed_claim(service, c)
    body = {"claim_id": ref, "apply_tombstone_repair": True, "run_regression": False}
    return "fault.repair", ref, "fault/pipeline", {"run_regression": False}, body, {}


def effect_state(db, batch, ref):
    checks = {
        "derived": ("SELECT execution_status FROM change_plans WHERE id=?", "applied"),
        "grant": ("SELECT COUNT(*) FROM agent_grants WHERE agent_id=?", 1),
        "snapshot": ("SELECT publication_state FROM meta_snapshots WHERE id=?", "published"),
        "repair": ("SELECT verification_status FROM claims WHERE id=?", "unverified"),
    }
    query, expected = checks[batch]
    with db.exclusive() as conn:
        return conn.execute(query, (ref,)).fetchone()[0] == expected


BATCHES = ["derived", "grant", "snapshot", "repair"]


@pytest.mark.parametrize("batch", BATCHES)
@pytest.mark.parametrize("order", ["revocation_first", "writer_first"])
def test_batch_revocation_serializes_with_consumption(service, monkeypatch, batch, order):
    c, g = client(service), sponsor(service.db, "personal", "projects")
    operation, ref, path, payload, data, extra = prepared_write(service, c, g, batch)
    key = mint(c, g, operation, ref, payload)
    ready, proceed, revoke_done = Event(), Event(), Event()
    original = service.db.transaction

    @contextmanager
    def interleave():
        outer = not service.db.connect().in_transaction
        if outer and order == "revocation_first":
            ready.set()
            assert proceed.wait(10)
        with original() as conn:
            if outer and order == "writer_first":
                ready.set()
                assert proceed.wait(10)
            yield conn

    monkeypatch.setattr(service.db, "transaction", interleave)
    request_headers = headers(key) | extra
    with closing(Database(service.db.path)) as peer, ThreadPoolExecutor(2) as workers:
        def revoke():
            result = revoke_grant(peer, g["agent_id"])
            revoke_done.set()
            return result

        pending = workers.submit(c.post, "/api/v1/" + path, headers=request_headers, json=data)
        assert ready.wait(10)
        try:
            revoked = workers.submit(revoke)
            if order == "revocation_first":
                assert revoked.result(timeout=10)["ok"]
            else:
                assert not revoke_done.wait(0.05)
        finally:
            proceed.set()
        result = pending.result(timeout=10)
        assert revoked.result(timeout=10)["ok"]
        committed = order == "writer_first"
        assert result.status_code == (200 if committed else 403), result.text
        assert effect_state(peer, batch, ref) is committed
        row = peer.connect().execute("SELECT consumed_at FROM change_permits WHERE permit_id=?",
                                     (key["permit_id"],)).fetchone()
        assert bool(row["consumed_at"]) is committed


CRASH_WORKER = """
import json, os, sys
from contextlib import contextmanager
from pathlib import Path
from fastapi.testclient import TestClient
from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.storage.db import Database

packet = json.load(sys.stdin)
db = Database(Path(sys.argv[1]))
app = create_app(MemoryService(db, EventBus()), access_token="isolated-test-node")
original = db.transaction

@contextmanager
def stop_before_commit():
    outer = not db.connect().in_transaction
    with original() as conn:
        yield conn
        if outer and conn.execute(
            "SELECT consumed_at FROM change_permits WHERE permit_id=?", (packet["key"],)
        ).fetchone()[0]:
            os._exit(72)

if sys.argv[2] == "before_commit":
    db.transaction = stop_before_commit
response = TestClient(app).post(packet["path"], headers=packet["headers"], json=packet["body"])
assert response.status_code == 200 and response.json()["write_permit"], response.text
os._exit(73)
"""


@pytest.mark.parametrize("batch", BATCHES)
@pytest.mark.parametrize("point", ["before_commit", "after_commit"])
def test_batch_process_exit_recovery_and_replay(service, batch, point):
    from cognitive_memory.core.service import MemoryService
    from cognitive_memory.events.bus import EventBus

    c, g = client(service), sponsor(service.db, "personal", "projects")
    operation, ref, path, payload, data, extra = prepared_write(service, c, g, batch)
    key = mint(c, g, operation, ref, payload)
    db_path = service.db.path
    packet = dict(key=key["permit_id"], path="/api/v1/" + path, headers=headers(key) | extra, body=data)
    service.db.close()
    child = subprocess.run([sys.executable, "-B", "-c", CRASH_WORKER, str(db_path), point],
                           input=json.dumps(packet), text=True, encoding="utf-8", capture_output=True, timeout=35)
    committed = point == "after_commit"
    assert child.returncode == (73 if committed else 72), child.stderr
    with closing(Database(db_path)) as reopened:
        c = client(MemoryService(reopened, EventBus()))
        proof = receipt(c, key).json()
        assert proof["status"] == ("committed" if committed else "not_consumed")
        assert effect_state(reopened, batch, ref) is committed
        result = c.post(packet["path"], headers=packet["headers"], json=data).json()
        assert result["write_permit"]["replayed"] is committed
        assert effect_state(reopened, batch, ref)
        replay = c.post(packet["path"], headers=packet["headers"], json=data).json()
        assert replay["write_permit"]["replayed"]
        assert "agent_token" not in replay
        assert replay["write_permit"]["receipt_sha256"] == result["write_permit"]["receipt_sha256"]

def test_snapshot_publish_rejects_changed_item_with_new_permit(service):
    from cognitive_memory.domain.models import MemoryUpdateIn
    c, g = client(service), sponsor(service.db, "personal")
    original = stores(service)
    payload = {"kind": "memory", "bank_id": "personal", "items": [{"id": original}]}
    _, draft = signed(c, g, "snapshot.build", "personal:memory", "snapshots/build", payload, payload, PUBLISHER)
    ref = draft["snapshot"]["id"]
    signed(c, g, "snapshot.validate", ref, f"snapshots/{ref}/validate", extra=PUBLISHER)
    service.update_memory(original, MemoryUpdateIn(content="合成修订"))
    key = mint(c, g, "snapshot.publish", ref)
    result = c.post(f"/api/v1/snapshots/{ref}/publish", headers=headers(key) | PUBLISHER)
    assert result.json()["detail"]["code"] == "snapshot_validation_stale"
    assert receipt(c, key).json()["status"] == "not_consumed"
    unknown = {"kind": "memory", "bank_id": "personal", "items": [{"id": stores(service, "projects")}]}
    denied = c.post("/api/v1/write-permits", headers=headers(g),
                    json={"operation": "snapshot.build", "target_id": "personal:memory", "payload": unknown})
    assert denied.status_code == 403


def test_conflict_evidence_requires_canonical_bank_and_compensates_link(service):
    from cognitive_memory.domain.models import ObservationIn
    from cognitive_memory.evidence.object_store import EvidenceObjectStore

    c, g = client(service), sponsor(service.db, "personal")
    a, b = stores(service), stores(service)
    linked = service.link_memories(from_id=a, to_id=b, relation="contradicts")
    ConflictGovernance(service).sync_from_relations()
    case = f"cf_{linked['id']}"
    observation = service.capture_observation(ObservationIn(source_kind="user_statement", content="合成观察")).id
    spec = {"memory_id": a, "observation_id": observation}
    body = {"scheme": "invalidate_or_dismiss", "dismiss": True, "evidence_attach": [spec]}
    denied = c.post("/api/v1/write-permits", headers=headers(g),
                    json={"operation": "conflict.commit", "target_id": case, "payload": body})
    assert denied.status_code == 403
    result = EvidenceObjectStore(service.db).create(source_type="observation", source_ref=observation,
                                                   bank_id="personal", producer="synthetic")
    assert result["ok"]
    signed(c, g, "conflict.commit", case, f"conflicts/{case}/commit", body, body | {"confirm": True})
    assert observation in service.get_memory(a)["source_ids"]
    signed(c, g, "conflict.rollback", case, f"conflicts/{case}/rollback", body={"confirm": True})
    assert observation not in service.get_memory(a)["source_ids"]
    assert service.db.connect().execute(
        "SELECT COUNT(*) FROM memory_evidence WHERE memory_id=? AND observation_id=?", (a, observation)
    ).fetchone()[0] == 0
