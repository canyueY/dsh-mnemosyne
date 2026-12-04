import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from hashlib import sha256
import subprocess
import sys
from threading import Event

from fastapi.testclient import TestClient
import pytest

from cognitive_memory.api.app import create_app
from cognitive_memory.cognition.conflict_governance import ConflictGovernance
from cognitive_memory.cognition.execution_receipts import ExecutionReceiptStore
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.knowledge.store import KnowledgeStore
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.governance.capability_gate import set_capability_level
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.sdk.client import MnemosyneClient
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.strategy_store import StrategyStore
from tests.support import seed_evidence
from test_consolidation_round import service
from test_theory_loops import env, learning


NODE={"Authorization":"Bearer isolated-test-node"}


def client(service):
    return TestClient(create_app(service,access_token="isolated-test-node"))


def access(db,bank="personal",agent="synthetic-permit-review"):
    register_agent(db,agent_id=agent)
    issued=issue_grant(db,agent,permissions=["memory.write"],banks=[bank])
    return dict(agent_id=agent,grant_id=issued["grant"]["id"],agent_token=issued["agent_token"])


def mint(c,g,operation,target,payload=None):
    response=c.post("/api/v1/write-permits",headers=NODE|MnemosyneClient._permit_headers(g),
                    json=dict(operation=operation,target_id=target,payload=payload or {}))
    assert response.status_code==200,response.text
    return g|response.json()


def headers(p):
    return NODE|MnemosyneClient._permit_headers(p)


def receipt(c,p):
    return c.get(f'/api/v1/write-permits/{p["permit_id"]}/receipt',headers=headers(p))


def plan_for(s):
    memory=s.propose_memory(MemoryProposeIn(content="合成工位识别",bank_id="personal"))
    plan=s.store_change_plan({
        "change_type":"INVALIDATE","confidence":.9,"risk_level":"medium","approval_requirement":"human",
        "execution_status":"proposed","target_memory_ids":[memory.id],
        "expected_changes":{"sandbox":{"ok":True,"rollback_plan":"restore prior status"}},
    })
    return memory.id,plan


def test_change_plan_http_apply_receipt_replay_and_guarded_rollback(service):
    memory,plan=plan_for(service)
    g,c=access(service.db),client(service)
    path=f"/api/v1/changes/plans/{plan}"
    no_permit=c.post(path+"/apply",headers=NODE,json={"confirm":True})
    assert no_permit.status_code==428 and service.get_memory(memory)["version"]==1
    p=mint(c,g,"change_plan.apply",plan)
    alt=mint(c,g,"change_plan.apply",plan)
    response=c.post(path+"/apply",headers=headers(p),json={"confirm":True})
    assert response.status_code==200,response.text
    proof=response.json()["write_permit"]
    assert proof["receipt"]["operation"]=="change_plan.apply" and proof["receipt"]["bank_id"]=="personal"
    assert service.get_memory(memory)["status"]=="invalidated"
    replay=c.post(path+"/apply",headers=headers(p),json={"confirm":True})
    assert replay.json()["write_permit"]["replayed"] and replay.json()["write_permit"]["receipt_sha256"]==proof["receipt_sha256"]
    assert c.post(path+"/apply",headers=headers(alt),json={"confirm":True}).status_code==409
    confirmed=receipt(c,p).json()
    body=json.dumps(confirmed["receipt"],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    assert sha256(body).hexdigest()==confirmed["receipt_sha256"]
    v=service.get_memory(memory)["version"]
    rb=mint(c,g,"change_plan.rollback",plan)
    assert c.post(path+"/rollback",headers=headers(p)).status_code==409
    done=c.post(path+"/rollback",headers=headers(rb))
    assert done.status_code==200,done.text
    assert service.get_memory(memory)["version"]==v+1
    assert service.get_memory(memory)["status"]=="candidate"


def test_stale_business_revision_blocks_rollback_even_when_fresh_permit_requested(service):
    memory,plan=plan_for(service)
    g,c=access(service.db),client(service)
    key=mint(c,g,"change_plan.apply",plan)
    assert c.post(f"/api/v1/changes/plans/{plan}/apply",headers=headers(key),json={"confirm":True}).json()["ok"]
    service.update_memory(memory,MemoryUpdateIn(metadata={"other_write":True}))
    blocked=c.post("/api/v1/write-permits",headers=headers(g),json={"operation":"change_plan.rollback","target_id":plan})
    assert blocked.status_code==409 and blocked.json()["detail"]["code"]=="compensation_revision_changed"


def test_strategy_and_execution_keep_their_existing_gates_and_write_permits(service):
    c,g=client(service),access(service.db)
    strat=StrategyStore(service.db).propose("scoped",scope={"bank_id":"personal"})["strategy"]["id"]
    activation=mint(c,g,"strategy.activate",strat)
    denied=c.post(f"/api/v1/strategies/{strat}/activate",headers=headers(activation)).json()
    assert denied["detail"]=="capability_locked"
    assert receipt(c,activation).json()["status"]=="not_consumed"
    set_capability_level(service.db, "RL_POLICY_DEPLOYMENT", level="CONTROLLED", enabled=True)
    activated = c.post(f"/api/v1/strategies/{strat}/activate", headers=headers(activation))
    assert activated.json()["strategy"]["status"] == "active"
    assert receipt(c, activation).json()["status"] == "committed"
    retiring=mint(c,g,"strategy.retire",strat)
    response=c.post(f"/api/v1/strategies/{strat}/retire",headers=headers(retiring))
    assert response.json()["strategy"]["status"]=="retired"
    proposal=ExecutionReceiptStore(service.db).plan_action(actor=g["agent_id"],bank_id="personal",
                    capability="synthetic",payload={"sample":True},expected_state_version=1,
                    idempotency_key="permit-adopt")
    ref=proposal["proposal_id"]
    ExecutionReceiptStore(service.db).save_config(ref)
    sdk=MnemosyneClient("http://testserver","isolated-test-node",session=c)
    key=g|sdk.issue_write_permit(g,"execution.adopt",ref)
    assert sdk.execution_adopt(ref,permit=key)["phase"]=="adopted"
    assert sdk.read_write_permit(key)["status"]=="committed"


def test_learning_apply_and_rollback_via_guarded_sdk(env):
    ctx,loops=env
    sid,uid,*_=learning(env)
    assert loops.evaluate(uid)["passed"]
    g=access(ctx.db)
    c=client(ctx.service)
    sdk=MnemosyneClient("http://testserver","isolated-test-node",session=c)
    p=g|sdk.issue_write_permit(g,"learning.apply",uid)
    blocked=sdk.apply_learning_update(uid,confirm=True,permit=p)
    assert blocked["ok"] is False and sdk.read_write_permit(p)["status"]=="not_consumed"
    set_capability_level(ctx.db,"SCHEMA_MUTATION",level="CONTROLLED",enabled=True)
    applied=sdk.apply_learning_update(uid,confirm=True,permit=p)
    assert applied["schema"]["state"]=="ACTIVE"
    rb=g|sdk.issue_write_permit(g,"learning.rollback",uid)
    assert sdk.rollback_learning_update(uid,confirm=True,permit=rb)["schema"]["state"]=="PROPOSED"
    assert ctx.service.get_cognitive_schema(sid)["state"]=="PROPOSED"


@pytest.mark.parametrize("order",["revoke_wins","writer_wins"])
def test_http_governed_write_serializes_against_revocation(service,monkeypatch,order):
    memory,plan=plan_for(service)
    c,g=client(service),access(service.db)
    p=mint(c,g,"change_plan.apply",plan)
    begun,advance,revoked=Event(),Event(),Event()
    tx=service.db.transaction
    @contextmanager
    def intercepted():
        outer=not service.db.connect().in_transaction
        if outer and order=="revoke_wins":
            begun.set()
            assert advance.wait(6)
        with tx() as conn:
            if outer and order=="writer_wins":
                begun.set()
                assert advance.wait(6)
            yield conn
    monkeypatch.setattr(service.db,"transaction",intercepted)
    with closing(Database(service.db.path)) as peer, ThreadPoolExecutor(2) as pool:
        def revoke():
            revoke_grant(peer,g["agent_id"])
            revoked.set()
        pending=pool.submit(c.post,f"/api/v1/changes/plans/{plan}/apply",headers=headers(p),json={"confirm":True})
        assert begun.wait(6)
        try:
            revocation=pool.submit(revoke)
            if order=="revoke_wins":
                revocation.result(timeout=6)
            else:
                assert not revoked.wait(.05)
        finally:
            advance.set()
        response=pending.result(timeout=6)
        revocation.result(timeout=6)
    assert response.status_code==(403 if order=="revoke_wins" else 200),response.text
    assert service.get_memory(memory)["version"]==(1 if order=="revoke_wins" else 2)
    assert receipt(c,p).status_code==403


CRASH = """
import json, os, sys
from contextlib import contextmanager
from pathlib import Path
from fastapi.testclient import TestClient
from cognitive_memory.api.app import create_app
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.storage.db import Database
from cognitive_memory.sdk.client import MnemosyneClient
data=json.loads(sys.stdin.read())
db=Database(Path(sys.argv[1]))
service=MemoryService(db,EventBus())
app=create_app(service,access_token='isolated-test-node')
orig=db.transaction
@contextmanager
def stop_after_receipt():
    outer=not db.connect().in_transaction
    with orig() as conn:
        yield conn
        if outer and conn.execute('SELECT consumed_at FROM change_permits WHERE permit_id=?',(data['p']['permit_id'],)).fetchone()[0]:
            os._exit(72)
if sys.argv[2]=='before_commit':
    db.transaction=stop_after_receipt
head={'Authorization':'Bearer isolated-test-node',**MnemosyneClient._permit_headers(data['p'])}
resp=TestClient(app).post('/api/v1/changes/plans/'+data['plan']+'/apply',headers=head,json={'confirm':True})
assert resp.status_code==200 and resp.json()['write_permit']
os._exit(73)
"""


@pytest.mark.parametrize("point",["before_commit","after_commit"])
def test_http_process_crash_recovery_reconciles_business_and_permit(service,point):
    memory,plan=plan_for(service)
    c,g=client(service),access(service.db)
    p=mint(c,g,"change_plan.apply",plan)
    path=service.db.path
    service.db.close()
    task=subprocess.run([sys.executable,"-B","-c",CRASH,str(path),point],
                        input=json.dumps(dict(p=p,plan=plan)),text=True,encoding="utf-8",capture_output=True,timeout=27)
    assert task.returncode==(72 if point=="before_commit" else 73),task.stderr
    with closing(Database(path)) as db:
        reopened=MemoryService(db,EventBus())
        c=client(reopened)
        state=receipt(c,p).json()
        durable=point=="after_commit"
        assert state["status"]==("committed" if durable else "not_consumed")
        assert reopened.get_memory(memory)["version"]==(2 if durable else 1)
        result=c.post(f"/api/v1/changes/plans/{plan}/apply",headers=headers(p),json={"confirm":True})
        assert result.json()["write_permit"]["replayed"] is durable
        assert reopened.get_memory(memory)["version"]==2


def test_permit_grant_is_explicit_bank_scoped_and_does_not_authorize_admin_surface(service):
    _,plan=plan_for(service)
    wrong=access(service.db,"projects")
    c=client(service)
    spec={"operation":"change_plan.apply","target_id":plan}
    assert c.post("/api/v1/write-permits",headers=headers(wrong),json=spec).status_code==403
    correct=access(service.db,"personal","owned")
    assert c.post("/api/v1/write-permits",headers=MnemosyneClient._permit_headers(correct),json=spec).status_code==401

def test_conflict_governance_consumes_distinct_commit_and_compensation_permits(service):
    c, g = client(service), access(service.db)
    left, right = [service.propose_memory(MemoryProposeIn(content=text, bank_id="personal")).id
                   for text in ("合成灯亮", "合成灯灭")]
    service.link_memories(from_id=left, to_id=right, relation="contradicts")
    ConflictGovernance(service).sync_from_relations()
    ref = service.db.connect().execute("SELECT id FROM conflict_cases").fetchone()[0]
    path = f"/api/v1/conflicts/{ref}"
    body = {"scheme": "invalidate_or_dismiss", "dismiss": True}
    permit = mint(c, g, "conflict.commit", ref, body)
    saved = c.post(path + "/commit", headers=headers(permit), json=body | {"confirm": True})
    assert saved.status_code == 200, saved.text
    replay = c.post(path + "/commit", headers=headers(permit), json=body | {"confirm": True})
    assert replay.json()["write_permit"]["replayed"]
    undo = mint(c, g, "conflict.rollback", ref)
    rolled = c.post(path + "/rollback", headers=headers(undo), json={"confirm": True})
    assert rolled.status_code == 200, rolled.text
    assert rolled.json()["write_permit"]["receipt"]["operation"] == "conflict.rollback"


def test_scoped_schema_http_uses_plan_and_keeps_gate(service):
    c, g = client(service), access(service.db)
    sid = service.store_cognitive_schema({"name": "合成图式", "bank_id": "personal"})
    alias = c.post(f"/api/v1/schemas/{sid}/assimilate", headers=NODE, json={"confirm": True})
    assert alias.json()["detail"]["code"] == "scoped_schema_plan_required"
    plan = service.store_cognitive_change_plan({
        "targetSchemaIds": [sid], "operation": "REFINE",
        "proposed_patch": {"description": "修订后的合成范围"},
    })
    permit = mint(c, g, "schema.apply", plan)
    path = f"/api/v1/schemas/plans/{plan}/apply"
    denied = c.post(path, headers=headers(permit), json={"confirm": True})
    assert denied.json()["detail"] == "capability_locked"
    assert receipt(c, permit).json()["status"] == "not_consumed"
    set_capability_level(service.db, "SCHEMA_MUTATION", level="CONTROLLED", enabled=True)
    applied = c.post(path, headers=headers(permit), json={"confirm": True})
    assert applied.json().get("ok"), applied.text
    assert service.get_cognitive_schema(sid)["description"] == "修订后的合成范围"


def test_claim_and_knowledge_permits_pin_evidence_and_prevent_payload_replay(service):
    c, g = client(service), access(service.db)
    claims = ClaimStore(service.db)
    claim = claims.propose_from_text("我喜欢合成咖啡", bank_id="personal")["claim_id"]
    evidence = seed_evidence(service.db, "evd_scoped_ok")
    foreign = seed_evidence(service.db, "evd_scoped_other", bank="projects")
    assert claims.attach_evidence(claim, evidence)["ok"]
    endpoint = f"/api/v1/claims/{claim}/verify"
    wrong = c.post("/api/v1/write-permits", headers=headers(g), json={
        "operation": "claim.verify", "target_id": claim, "payload": {"evidence_refs": [foreign]},
    })
    assert wrong.status_code == 403
    exact = {"evidence_refs": [evidence]}
    permit = mint(c, g, "claim.verify", claim, exact)
    verified = c.post(endpoint, headers=headers(permit), json=exact)
    assert verified.json().get("ok"), verified.text
    assert c.post(endpoint, headers=headers(permit), json=exact | {"evidence_still_valid": False}).status_code == 409
    world = KnowledgeStore(service.db).propose(kind="claim_knowledge", name="合成偏好", claim_ids=[claim])
    assert world["ok"], world
    ref = world["knowledge"]["id"]
    active = mint(c, g, "knowledge.status", ref, {"status": "active"})
    saved = c.post(f"/api/v1/knowledge/{ref}/status", headers=headers(active), json={"status": "active"})
    assert saved.json().get("ok"), saved.text
    assert KnowledgeStore(service.db).get(ref)["status"] == "active"


def test_different_workers_cannot_consume_the_same_permit_twice(service):
    memory, plan = plan_for(service)
    c, g = client(service), access(service.db)
    permit = mint(c, g, "change_plan.apply", plan)
    with closing(Database(service.db.path)) as db, ThreadPoolExecutor(2) as workers:
        other = client(MemoryService(db, EventBus()))
        path = f"/api/v1/changes/plans/{plan}/apply"
        first, second = [workers.submit(node.post, path, headers=headers(permit), json={"confirm": True})
                         for node in (c, other)]
        responses = [task.result(timeout=10) for task in (first, second)]
    assert all(response.status_code == 200 for response in responses)
    proofs = [response.json()["write_permit"] for response in responses]
    assert sum(bool(proof.get("replayed")) for proof in proofs) == 1
    assert proofs[0]["receipt_sha256"] == proofs[1]["receipt_sha256"]
    assert service.get_memory(memory)["version"] == 2

def test_http_commit_unknown_reconciles_consumed_permit(service, monkeypatch):
    memory, plan = plan_for(service)
    c, g = client(service), access(service.db)
    permit = mint(c, g, "change_plan.apply", plan)
    original = service.db.transaction

    @contextmanager
    def lost_acknowledgment():
        outer = not service.db.connect().in_transaction
        with original() as conn:
            yield conn
        if outer:
            raise sqlite3.OperationalError("synthetic lost commit acknowledgment")

    path = f"/api/v1/changes/plans/{plan}/apply"
    with monkeypatch.context() as inject:
        inject.setattr(service.db, "transaction", lost_acknowledgment)
        result = c.post(path, headers=headers(permit), json={"confirm": True})
    assert result.status_code == 503
    assert result.json()["detail"]["code"] == "commit_unknown"
    assert receipt(c, permit).json()["status"] == "committed"
    assert service.get_memory(memory)["version"] == 2
    replay = c.post(path, headers=headers(permit), json={"confirm": True})
    assert replay.json()["write_permit"]["replayed"]
    assert service.get_memory(memory)["version"] == 2


def test_foreign_tms_effect_blocks_evidence_assessment_after_permit_issued(service):
    from cognitive_memory.tms.store import TmsStore

    c, g = client(service), access(service.db)
    evidence = seed_evidence(service.db, "evd_late_link")
    payload = {"state": "revoked"}
    key = mint(c, g, "evidence.assess", evidence, payload)
    foreign = ClaimStore(service.db).propose_from_text("我喜欢合成红茶", bank_id="projects")["claim_id"]
    assert TmsStore(service.db).add_and_persist(foreign, [evidence], kind="support")["ok"]
    result = c.post(f"/api/v1/evidences/{evidence}/assessment", headers=headers(key), json=payload)
    assert result.status_code == 403, result.text
    assert result.json()["detail"]["code"] == "target_scope_unbound"
    assert receipt(c, key).json()["status"] == "not_consumed"
    assert service.db.connect().execute("SELECT validation_state FROM evidences WHERE id=?", (evidence,)).fetchone()[0] == "valid"
