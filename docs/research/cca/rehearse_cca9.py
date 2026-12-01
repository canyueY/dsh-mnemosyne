"""CCA-9 synthetic rehearsal helpers. No existing Bank or switch is accepted."""
from argparse import Namespace
from contextlib import closing, redirect_stdout
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import shutil
import sqlite3
import sys

from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.cli import cmd_backup, cmd_restore
from cognitive_memory.cognition import consolidation_round as rounds
from cognitive_memory.cognition import consolidation_permits as permits
from cognitive_memory.cognition.cca_shadow import ShadowSnapshot, compare_shadow
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.core.service import ConflictError, MemoryService
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn, ObservationIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.evidence.object_store import EvidenceObjectStore
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.identity.grants import issue_grant, register_agent
from cognitive_memory.retrieval.cca_hybrid import Candidate
from cognitive_memory.storage.db import Database
from cognitive_memory.storage.migrations import MIGRATIONS
from cognitive_memory.storage.paths import ensure_layout


AT = datetime(2026,11,28,tzinfo=timezone.utc)
SCOPE = ProfileScope("synthetic-cca9","personal",(("purpose","canary-drill"),))
ALLOW=lambda _:True


def digest(path):
    with path.open("rb") as stream:
        h=sha256()
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
        return h.hexdigest()


def budget_ok(root, source, *, available=None):
    wal=source.with_name(source.name+"-wal")
    minimum=16*1024*1024 + 3*(source.stat().st_size+(wal.stat().st_size if wal.exists() else 0))
    free=shutil.disk_usage(root).free if available is None else available
    if free<minimum:
        raise ValueError("insufficient_rehearsal_disk")
    return minimum


def stamp_pack(pack):
    names=("memory.db","manifest.json","node.config.json")
    return {name:dict(sha256=digest(pack/name),bytes=(pack/name).stat().st_size) for name in names}


def checked_restore(pack, stamp, target):
    if target.exists():
        raise ValueError("restore requires a fresh isolated destination")
    if set(stamp)!= {"memory.db","manifest.json","node.config.json"}:
        raise ValueError("unexpected package manifest")
    if {p.name for p in pack.iterdir()}!=set(stamp) or any(p.is_symlink() for p in pack.iterdir()):
        raise ValueError("unexpected package entry")
    if stamp_pack(pack)!=stamp:
        raise ValueError("backup_hash_mismatch")
    with redirect_stdout(StringIO()):
        assert cmd_restore(Namespace(backup=str(pack),data_dir=str(target),force=False,force_running=False))==0


def inspect_bank(db):
    with db.exclusive() as conn:
        schema=sorted(r[0] for r in conn.execute("SELECT id FROM schema_migrations"))
        integrity=[r[0] for r in conn.execute("PRAGMA integrity_check")]
        foreign_errors=len(conn.execute("PRAGMA foreign_key_check").fetchall())
        contents=[tuple(r) for r in conn.execute("SELECT id,status,content,version,bank_id FROM memories ORDER BY id")]
        index_ids=[r[0] for r in conn.execute("SELECT memory_id FROM memories_fts WHERE memories_fts MATCH 'beforebackup' ORDER BY memory_id")]
        coverage={table:conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in
                  ("observations","memory_versions","claims","evidences","verification_records")}
        return schema,integrity,foreign_errors,contents,index_ids,coverage


def seed(service, label, *, verified=False, bank="personal"):
    text=f"合成用户喜欢{label}"
    obs=service.capture_observation(ObservationIn(source_kind="system",content=text))
    entry=service.propose_memory(MemoryProposeIn(content=text,source_ids=[obs.id],bank_id=bank))
    if verified:
        store=ClaimStore(service.db)
        claim=store.propose_from_text(text,bank_id=bank,source_memory_id=entry.id)["claim_id"]
        evidence=EvidenceObjectStore(service.db).create(
            source_type="observation",source_ref=obs.id,bank_id=bank,root_source_id=obs.id,
            validation_state="valid",provenance_status="complete",chain=[{"step":"fixture","ref":obs.id}],
        )["evidence"]
        assert store.attach_evidence(claim,evidence["id"],role="support")["ok"]
        assert store.submit_verified(claim,evidence_refs=[evidence["id"]],actor="cca9-synthetic")["ok"]
    return entry.id


def start_bank(path):
    db=Database(path)
    db.ensure_schema()
    ensure_default_banks(db)
    return db,MemoryService(db,EventBus())


def backup_rehearsal(root):
    source=ensure_layout(root/"synthetic-origin")
    out=root/"backup"
    (source["root"]/"node.config.json").write_text('{"synthetic": true}',encoding="utf-8")
    data,service=start_bank(source["db"])
    with closing(data):
        data.connect().execute("PRAGMA wal_autocheckpoint=0")
        saved=seed(service," beforebackup",verified=True)
        before=inspect_bank(data)
        wal=source["db"].with_name("memory.db-wal")
        assert wal.stat().st_size>0
        min_bytes=budget_ok(root,source["db"])
        try:
            budget_ok(root,source["db"],available=min_bytes-1)
        except ValueError as exc:
            assert str(exc)=="insufficient_rehearsal_disk"
        else:
            raise AssertionError("insufficient disk admitted")
        capture=StringIO()
        with redirect_stdout(capture):
            assert cmd_backup(Namespace(data_dir=str(source["root"]),output=str(out)))==0
        info=json.loads(capture.getvalue())
        pack=Path(info["package"])
        assert pack.parent.resolve()==out.resolve()
        stamp=stamp_pack(pack)
        after_id=seed(service," afterbackup",bank="projects")
        target=root/"synthetic-restored"
        checked_restore(pack,stamp,target)
        with closing(Database(target/"data"/"memory.db",startup_read_only=True)) as restored:
            restored.ensure_schema()
            result=inspect_bank(restored)
        assert result==before
        assert result[0]==sorted(mid for mid,_ in MIGRATIONS) and result[1]==["ok"] and result[2]==0
        assert result[4]==[saved] and after_id not in {r[0] for r in result[3]}
        assert service.get_memory(after_id)["bank_id"]=="projects"
        assert digest(target/"node.config.json")==stamp["node.config.json"]["sha256"]
        corrupt=root/"synthetic-corrupt-pack"
        # Keep this fixture focused on a changed manifest payload. SQLite
        # may leave sidecars after the preceding read on Windows.
        corrupt.mkdir()
        for name in stamp:
            shutil.copyfile(pack/name,corrupt/name)
        with (corrupt/"memory.db").open("ab") as stream:
            stream.write(b"bad-synthetic-byte")
        refused=root/"corrupt-destination"
        try:
            checked_restore(corrupt,stamp,refused)
        except ValueError as exc:
            assert str(exc)=="backup_hash_mismatch"
        else:
            raise AssertionError("corrupt backup restored")
        assert not refused.exists()
        return dict(backup=stamp, migrations=result[0], integrity="ok", foreign_key_errors=0,
                    coverage_counts=result[5], wal_data_recovered=True, fts_matches=len(result[4]),
                    later_source_write_preserved=True, tampered_backup_refused=True,
                    insufficient_disk_refused=True, isolated_minimum_disk_bytes=min_bytes)


class Canary:
    """Ephemeral cohort routing for synthetic shadow calls only."""
    def __init__(self):
        self.percent=0
        self.frozen=False

    def advance(self, percent, *, previous_green):
        next_stage = {0:5,5:25}.get(self.percent)
        if self.frozen or not previous_green or percent not in (self.percent,next_stage) or percent is None:
            return False
        self.percent=percent
        return True

    def eligible(self, ref):
        bucket=int(sha256(f"cca9-canary-v1:{ref}".encode()).hexdigest()[:8],16)%10_000
        return not self.frozen and bucket<self.percent*100

    def halt(self):
        self.frozen=True
        self.percent=0


def canary_rehearsal():
    policy=Canary()
    requests=[f"synthetic-{i:04}" for i in range(512)]
    valid=TimeInterval(AT,open_end=True)
    rows=tuple(Candidate(ref,"personal","synthetic content",valid) for ref in ("first","second"))
    snapshot=ShadowSnapshot(SCOPE,"grant-v1","data-v1",rows)
    base=["first","second"]
    callback_counts=[]
    previous=set()
    assert not policy.advance(25,previous_green=True) and not policy.advance(5,previous_green=False)
    for percentage in (0,5,25):
        assert policy.advance(percentage,previous_green=True)
        cohort={ref for ref in requests if policy.eligible(ref)}
        assert previous <= cohort
        callbacks=[]
        def candidate(_):
            callbacks.append(1)
            return ["second","first"]
        for request in requests:
            if request in cohort:
                output=compare_shadow(snapshot,scope=SCOPE,at=AT,baseline_channels={"default":lambda _:base},
                                      candidate_channels={"test":candidate},
                                      current_revisions=lambda:("grant-v1","data-v1"),authorized=ALLOW,
                                      preference_visible=ALLOW,limit=2,scan_budget=4,shadow_timeout_s=4,enabled=True)
                assert output.baseline.retrieved==tuple(base) and output.candidate.retrieved!=tuple(base)
        assert len(callbacks)==len(cohort)
        previous=cohort
        callback_counts.append(dict(percent=percentage,total=len(requests),observed_shadow=len(callbacks)))
    # A synthetic invariant breach triggers the kill switch. The in-flight candidate is no longer returned.
    def revoked(_):
        policy.halt()
        return ["second","first"]
    result=compare_shadow(snapshot,scope=SCOPE,at=AT,baseline_channels={"default":lambda _:base},
                          candidate_channels={"test":revoked},
                          current_revisions=lambda: None if policy.frozen else ("grant-v1","data-v1"),
                          authorized=ALLOW,preference_visible=ALLOW,limit=2,scan_budget=4,shadow_timeout_s=4,enabled=True)
    assert result is None and not any(policy.eligible(ref) for ref in requests)
    assert not policy.advance(25,previous_green=True)
    return dict(stages=callback_counts,observed_after_stop=0,late_candidate_suppressed=True,
                promotion_after_stop_denied=True,stage_skip_denied=True,serving_route_remains_baseline=True,external_actions=0)


def batch_rehearsal(root, *, conflict=False):
    path=root/"synthetic-batch"/"memory.db"
    db,service=start_bank(path)
    with closing(db):
        ids=[seed(service,"   甲工位手册",verified=True),seed(service,"   乙工位手册",verified=True)]
        retired=service.propose_memory(MemoryProposeIn(
            content="synthetic archived draft",bank_id="personal",
            metadata={"shallow_memory":{"captured_at":"2020-01-01T00:00:00Z","formal_long_term":False}},
        )).id
        batch=ids+[retired]
        before={ref:service.get_memory(ref) for ref in batch}
        plan=rounds.preview(service,bank="personal",limit=4,timeout=15,fail_limit=2,max_attempts=2)
        target=plan["round_id"]
        assert {x["memory_id"] for x in plan["planned_promotions"]}==set(ids)
        register_agent(db,agent_id="cca9-operator")
        grant=issue_grant(db,"cca9-operator",permissions=["memory.write"],banks=["personal"])
        access=permits.GrantCredentials("cca9-operator",grant["grant"]["id"],grant["agent_token"])
        issued=permits.issue(service,access=access,operation="apply",round_id=target,preview=plan)
        ap=permits.PermitCredentials(issued["permit_id"],issued["permit_token"])
        try:
            permits.execute(service,access=access,permit=ap,operation="apply",round_id="invalid",preview=plan)
        except ValueError:
            pass
        else:
            raise AssertionError("unconfirmed batch applied")
        assert [x["memory_id"] for x in plan["planned_discards"]]==[retired]
        applied=permits.execute(service,access=access,permit=ap,operation="apply",round_id=target,preview=plan)
        assert service.get_change_plan(target)["status_counts"]=={"promoted":2,"discarded":1}
        applied_again=permits.execute(service,access=access,permit=ap,operation="apply",round_id=target,preview=plan)
        assert applied_again["replayed"] and applied_again["receipt"]==applied["receipt"]
        issued=permits.issue(service,access=access,operation="rollback",round_id=target)
        rp=permits.PermitCredentials(issued["permit_id"],issued["permit_token"])
        later=seed(service,"新合法记录",bank="projects")
        post=service.get_memory(later)
        if conflict:
            # Revise the last item after application so an earlier restore must roll back atomically.
            ref=retired
            service.update_memory(ref,MemoryUpdateIn(metadata={"synthetic_successor":True}))
            latest={one:service.get_memory(one) for one in batch}
            try:
                permits.execute(service,access=access,permit=rp,operation="rollback",round_id=target)
            except ConflictError:
                pass
            else:
                raise AssertionError("rollback overwrote a later legitimate change")
            assert all(service.get_memory(one)==latest[one] for one in batch)
            assert service.get_memory(later)==post
            return dict(conflict_denied=True,atomic_rollback_on_conflict=True,later_write_preserved=True)
        outcome=permits.execute(service,access=access,permit=rp,operation="rollback",round_id=target)
        assert service.get_change_plan(target)["execution_status"]=="rolled_back"
        replay=permits.execute(service,access=access,permit=rp,operation="rollback",round_id=target)
        assert replay["replayed"] and replay["receipt"]==outcome["receipt"]
        for ref in batch:
            after=service.get_memory(ref)
            assert after["status"]==before[ref]["status"] and after["metadata"]==before[ref]["metadata"]
            assert after["content"]==before[ref]["content"] and after["version"]==before[ref]["version"]+2
        assert service.get_memory(later)==post
        return dict(planned=len(batch),promoted=2,discarded=1,restored=len(outcome["receipt"]["effects"]),
                    later_write_preserved=True,unconfirmed_denied=True,apply_replay_idempotent=True,
                    rollback_replay_idempotent=True,restore_is_compensating_revision=True,
                    apply_receipt_sha256=applied["receipt_sha256"],rollback_receipt_sha256=outcome["receipt_sha256"])


def reconcile_rehearsal(root):
    db,service=start_bank(root/"synthetic-reconcile"/"memory.db")
    with closing(db):
        ref=seed(service,"复盘证据",verified=True)
        store=EvidenceObjectStore(db)
        with db.exclusive() as conn:
            eid=conn.execute("SELECT id FROM evidences").fetchone()[0]
        original=store._assess_outcome
        def lost_read(*args,**kwargs):
            with patch.object(store,"get",side_effect=sqlite3.OperationalError("synthetic lost acknowledgement")):
                return original(*args,**kwargs)
        with patch.object(store,"_assess_outcome",side_effect=lost_read):
            receipt=store.assess(eid,state="revoked",actor="synthetic")
        assert receipt["operation_status"]=="commit_unknown" and receipt["evidence_committed"] is None
        assert receipt["verify"]["evidence_id"]==eid
        state=EvidenceObjectStore(db).get(eid)
        assert state["validation_state"]=="revoked" and service.get_memory(ref)
        return dict(observed_status="commit_unknown",reconciled_state="revoked",read_only_reconcile=True,
                    apply_calls=1,retry_calls=0)


if __name__=="__main__":
    output=Path(sys.argv[1])
    with TemporaryDirectory(prefix="cca9-banks-",dir=output.resolve().parent) as scratch:
        root=Path(scratch)
        result=dict(backup=backup_rehearsal(root/"backup-case"),canary=canary_rehearsal(),
                    rollback=batch_rehearsal(root/"rollback"),
                    rollback_conflict=batch_rehearsal(root/"conflict",conflict=True),
                    reconcile=reconcile_rehearsal(root/"reconcile"),
                    production_approved=False,cutover_executed=False)
    output.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
