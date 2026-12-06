from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import asdict, replace
from datetime import timedelta
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from threading import Event
from unittest.mock import patch

import pytest

from cognitive_memory.cognition import consolidation_permits as gate
from cognitive_memory.cognition import consolidation_round as rounds
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryUpdateIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import issue_grant, register_agent, revoke_grant
from cognitive_memory.storage.db import Database
from cognitive_memory.storage import migrations
from test_consolidation_round import candidate, preview, service


def grant(service, agent="test-operator", bank="personal"):
    register_agent(service.db,agent_id=agent)
    payload=issue_grant(service.db,agent,permissions=["memory.write"],banks=[bank])
    return gate.GrantCredentials(agent,payload["grant"]["id"],payload["agent_token"])


def permit(service, access, plan, operation="apply"):
    result=gate.issue(service,access=access,operation=operation,round_id=plan["round_id"],
                      preview=plan if operation=="apply" else None)
    return gate.PermitCredentials(result["permit_id"],result["permit_token"])


def execute(service, access, key, plan, operation="apply"):
    return gate.execute(service,access=access,permit=key,operation=operation,round_id=plan["round_id"],
                        preview=plan if operation=="apply" else None)


def test_one_receipt_and_rollback_with_binding_and_no_raw_tokens(service):
    item=candidate(service,"合成换道")
    access=grant(service)
    plan=preview(service)
    key=permit(service,access,plan)
    competing=permit(service,access,plan)
    assert gate.lookup(service,access=access,permit=key)["status"]=="not_consumed"
    for bogus in (replace(key,permit_token="wrong"),replace(key,permit_id="missing")):
        with pytest.raises(gate.PermitError,match="permit_denied"):
            execute(service,access,bogus,plan)
    with pytest.raises(gate.PermitError,match="permit_intent_mismatch"):
        execute(service,access,key,plan,"rollback")
    changed={**plan,"timeout":21}
    changed["digest"]=rounds._hash({k:v for k,v in changed.items() if k!="digest"})
    with pytest.raises(gate.PermitError,match="permit_intent_mismatch"):
        execute(service,access,key,changed)
    first=execute(service,access,key,plan)
    replay=execute(service,access,key,plan)
    assert not first["replayed"] and replay["replayed"]
    assert first["receipt_sha256"]==replay["receipt_sha256"] and service.get_memory(item)["version"]==2
    assert gate.lookup(service,access=access,permit=key)["receipt"]==first["receipt"]
    with pytest.raises(gate.PermitError,match="round_already_started"):
        execute(service,access,competing,plan)
    reversing=permit(service,access,plan,"rollback")
    restored=execute(service,access,reversing,plan,"rollback")
    assert execute(service,access,reversing,plan,"rollback")["replayed"]
    assert restored["receipt"]["effects"]==[{"memory_id":item,"version":3,"effect":"restored"}]
    with service.db.exclusive() as conn:
        stored=conn.execute("SELECT * FROM change_permits WHERE consumed_at IS NOT NULL").fetchall()
        assert len(stored)==2 and all(key.permit_token not in repr(tuple(row)) and access.agent_token not in repr(tuple(row))
                                     for row in stored)


def test_cross_bank_expiry_and_partial_batch_are_refused(service):
    a=candidate(service,"首项证据")
    b=candidate(service,"次项证据")
    plan=preview(service)
    wrong=grant(service,"foreign","projects")
    with pytest.raises(gate.PermitError,match="grant_denied"):
        permit(service,wrong,plan)
    access=grant(service)
    expired=permit(service,access,plan)
    with patch.object(gate,"_now",return_value=gate._now()+timedelta(hours=1)):
        with pytest.raises(gate.PermitError,match="permit_expired"):
            execute(service,access,expired,plan)
    key=permit(service,access,plan)
    changed=plan["planned_promotions"][-1]["memory_id"]
    service.update_memory(changed,MemoryUpdateIn(metadata={"changed":True}))
    original={ref:service.get_memory(ref) for ref in (a,b)}
    with pytest.raises(gate.PermitError,match="batch_preconditions_changed"):
        execute(service,access,key,plan)
    assert {ref:service.get_memory(ref) for ref in (a,b)}==original
    assert service.get_change_plan(plan["round_id"]) is None
    assert gate.lookup(service,access=access,permit=key)["status"]=="not_consumed"


@pytest.mark.parametrize("order",["revoke_first","writer_first"])
def test_revocation_and_permit_commit_serialize_across_connections(service,monkeypatch,order):
    ref=candidate(service,"撤权对照")
    access=grant(service)
    plan=preview(service)
    key=permit(service,access,plan)
    ready,resume,done=Event(),Event(),Event()
    transaction=service.db.transaction

    @contextmanager
    def pause():
        is_outer=not service.db.connect().in_transaction
        if is_outer and order=="revoke_first":
            ready.set()
            assert resume.wait(6)
        with transaction() as conn:
            if is_outer and order=="writer_first":
                ready.set()
                assert resume.wait(6)
            yield conn

    monkeypatch.setattr(service.db,"transaction",pause)
    with closing(Database(service.db.path)) as other:
        def revoke():
            revoke_grant(other,access.agent_id)
            done.set()
        with ThreadPoolExecutor(max_workers=2) as pool:
            running=pool.submit(execute,service,access,key,plan)
            assert ready.wait(6)
            try:
                revoking=pool.submit(revoke)
                if order=="revoke_first":
                    revoking.result(timeout=6)
                else:
                    assert not done.wait(.05)
            finally:
                resume.set()
            if order=="revoke_first":
                with pytest.raises(gate.PermitError,match="grant_denied"):
                    running.result(timeout=6)
            else:
                assert running.result(timeout=6)["status"]=="committed"
            revoking.result(timeout=6)
    assert service.get_memory(ref)["version"]==(1 if order=="revoke_first" else 2)
    with pytest.raises(gate.PermitError,match="grant_denied"):
        gate.lookup(service,access=access,permit=key)


CRASH = """
import json, os, sys
from contextlib import contextmanager
from pathlib import Path
from cognitive_memory.cognition import consolidation_permits as gate
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.storage.db import Database
payload=json.loads(sys.stdin.read())
db=Database(Path(sys.argv[1]))
service=MemoryService(db,EventBus())
original=db.transaction
@contextmanager
def exit_before_commit():
    outer=not db.connect().in_transaction
    with original() as conn:
        yield conn
        if outer and conn.execute('SELECT count(*) FROM change_permits WHERE consumed_at IS NOT NULL').fetchone()[0]:
            os._exit(72)
if sys.argv[2]=='before_commit':
    db.transaction=exit_before_commit
gate.execute(service,access=gate.GrantCredentials(**payload['access']),
             permit=gate.PermitCredentials(**payload['permit']),
             operation='apply',round_id=payload['plan']['round_id'],preview=payload['plan'])
os._exit(73)
"""


@pytest.mark.parametrize("point",["before_commit","after_commit"])
def test_real_process_exit_recovers_atomic_receipt_and_effect(service,point):
    ref=candidate(service,"进程重启")
    access=grant(service)
    plan=preview(service)
    key=permit(service,access,plan)
    payload=json.dumps(dict(access=asdict(access),permit=asdict(key),plan=plan))
    path=service.db.path
    service.db.close()
    proc=subprocess.run([sys.executable,"-B","-c",CRASH,str(path),point],
                        input=payload,text=True,encoding="utf-8",capture_output=True,timeout=20)
    assert proc.returncode==(72 if point=="before_commit" else 73),proc.stderr
    with closing(Database(path)) as db:
        reopened=MemoryService(db,EventBus())
        probe=gate.lookup(reopened,access=access,permit=key)
        applied=point=="after_commit"
        assert probe["status"]==("committed" if applied else "not_consumed")
        assert reopened.get_memory(ref)["version"]==(2 if applied else 1)
        result=execute(reopened,access,key,plan)
        assert result["replayed"] is applied and reopened.get_memory(ref)["version"]==2
        if applied:
            assert result["receipt_sha256"]==probe["receipt_sha256"]


def test_existing_cli_requires_permit_and_reconciles_read_only(service,tmp_path):
    ref=candidate(service,"命令行")
    access=grant(service)
    plan=preview(service)
    filename=tmp_path/"plan.json"
    filename.write_text(json.dumps(plan),encoding="utf-8")
    options=["--plan",str(filename),"--confirm",plan["round_id"]]
    command=[sys.executable,"-B","-m","cognitive_memory.cognition.consolidation_round",
             "--db",str(service.db.path),"--reports",str(tmp_path/"reports")]
    def call(args,body):
        return subprocess.run(command+args,input=json.dumps(body),text=True,encoding="utf-8",
                              capture_output=True,timeout=20)
    denied=call(["apply",*options],asdict(access))
    assert denied.returncode==2 and service.get_memory(ref)["version"]==1,denied.stderr
    issued=call(["permit-issue","--operation","apply",*options],asdict(access))
    assert issued.returncode==0,issued.stderr
    received=json.loads(issued.stdout)
    body={**asdict(access),**{k:received[k] for k in ("permit_id","permit_token")}}
    written=call(["apply",*options],body)
    assert written.returncode==0,written.stderr
    result=json.loads(written.stdout)
    verified=call(["permit-receipt"],body)
    assert verified.returncode==0,verified.stderr
    assert json.loads(verified.stdout)["receipt_sha256"]==result["receipt_sha256"]
    assert service.get_memory(ref)["version"]==2


def test_permit_migrations_preserve_existing_memory(tmp_path,monkeypatch):
    path=tmp_path/"old.sqlite"
    old=[row for row in migrations.MIGRATIONS if int(row[0].split("_")[0]) <= 39]
    with closing(sqlite3.connect(path)) as conn:
        with monkeypatch.context() as isolated:
            isolated.setattr(migrations,"MIGRATIONS",old)
            assert migrations.apply_migrations(conn)==[mid for mid,_ in old]
        conn.execute("INSERT INTO memories(id,type,status,content,created_at,updated_at) VALUES('old','episodic','candidate','synthetic','a','a')")
        conn.commit()
    with closing(Database(path)) as db:
        assert db.ensure_schema() == [
            "040_single_use_change_permits", "041_scoped_governed_write_permits",
            "042_permit_authority_scope", "043_grounded_dreaming", "044_sensenow_episodes",
            "045_ccp_scoped_projections",
        ]
        assert db.connect().execute("SELECT content FROM memories WHERE id='old'").fetchone()[0]=="synthetic"
    with closing(Database(path,startup_read_only=True)) as db:
        assert db.ensure_schema()==[]


def test_concurrent_replay_has_at_most_one_effect_and_resolved_receipt(service):
    ref=candidate(service,"重复请求")
    access=grant(service)
    plan=preview(service)
    key=permit(service,access,plan)
    entered,resume=Event(),Event()
    apply=rounds._apply_batch
    def blocked(*args,**kwargs):
        entered.set()
        assert resume.wait(5)
        return apply(*args,**kwargs)
    with closing(Database(service.db.path)) as second_db, patch.object(rounds,"_apply_batch",side_effect=blocked):
        peer=MemoryService(second_db,EventBus())
        with ThreadPoolExecutor(max_workers=1) as worker:
            current=worker.submit(execute,service,access,key,plan)
            try:
                assert entered.wait(5)
                with pytest.raises(RuntimeError,match="consolidation_round_busy"):
                    execute(peer,access,key,plan)
            finally:
                resume.set()
            first=current.result(timeout=5)
        replay=execute(peer,access,key,plan)
        assert replay["replayed"] and replay["receipt_sha256"]==first["receipt_sha256"]
        assert peer.get_memory(ref)["version"]==2

def test_041_migration_preserves_consumed_040_receipt(tmp_path, monkeypatch):
    from cognitive_memory.governance import write_permits as ledger
    from cognitive_memory.identity.grants import hash_token

    path = tmp_path / "permit-039.sqlite"
    with closing(Database(path)) as db:
        with monkeypatch.context() as isolated:
            isolated.setattr(migrations, "MIGRATIONS", [row for row in migrations.MIGRATIONS if int(row[0].split("_")[0]) <= 40])
            db.ensure_schema()
        op = grant(MemoryService(db, EventBus()))
        consumed_at = "2026-01-01T00:00:00+00:00"
        doc = dict(schema=1, permit_id="cp_fixture", round_id="r_fixture", operation="apply",
                   bank_id="personal", grant_id=op.grant_id, grant_revision=1,
                   intent_sha256="fixture-intent", consumed_at=consumed_at, effects=[])
        encoded = ledger._encode(doc)
        with db.transaction() as conn:
            conn.execute(
                """INSERT INTO change_permits(
                    permit_id, token_hash, grant_id, agent_id, grant_revision, bank_id, operation,
                    round_id, intent_sha256, issued_at, expires_at, consumed_at, receipt_json, receipt_sha256
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (doc["permit_id"], hash_token("fixture-permit"), op.grant_id, op.agent_id, 1, "personal",
                 "apply", doc["round_id"], doc["intent_sha256"], consumed_at, "2099-01-01T00:00:00+00:00",
                 consumed_at, encoded, ledger._sha(encoded)),
            )
    with closing(Database(path)) as db:
        assert db.ensure_schema() == [
            "041_scoped_governed_write_permits", "042_permit_authority_scope",
            "043_grounded_dreaming", "044_sensenow_episodes", "045_ccp_scoped_projections",
        ]
        proof = gate.lookup(MemoryService(db, EventBus()), access=op,
                            permit=gate.PermitCredentials(doc["permit_id"], "fixture-permit"))
        assert proof == {"status": "committed", "receipt": doc, "receipt_sha256": ledger._sha(encoded)}
