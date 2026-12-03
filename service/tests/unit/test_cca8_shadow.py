"""CCA-8 implementation-level shadow and E6 tests over real temporary Banks."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from threading import Event
import sqlite3

import pytest

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.cognition.cca_shadow import ShadowSnapshot, compare_shadow
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord
from cognitive_memory.cognition.profile_scope import ProfileScope
from cognitive_memory.core.service import MemoryService
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.events.bus import EventBus
from cognitive_memory.identity.grants import AgentAccessError, authenticate_agent, issue_grant, register_agent, revoke_grant
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.metacognition.diagnostics import Action
from cognitive_memory.retrieval.cca_hybrid import Candidate, lexical_channel
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.fencing import FencingError, WorkerLeaseManager
from cognitive_memory.strategy.watermarks import ConsumerWatermarkStore


AT = datetime(2026, 11, 28,tzinfo=timezone.utc)
SCOPE = ProfileScope("cca8-reader","personal",(("feature","shadow"),))
CURRENT = TimeInterval(AT-timedelta(days=1),open_end=True)


def shadow(snapshot, **kwargs):
    defaults=dict(scope=SCOPE, at=AT, baseline_channels={"hash":lexical_channel("synthetic lamp")},
                  candidate_channels={"dense":lexical_channel("synthetic lamp")},
                  current_revisions=lambda:(snapshot.grant_revision,snapshot.data_revision),
                  authorized=lambda _:True, preference_visible=lambda _:True, enabled=True,
                  limit=3,scan_budget=16,shadow_timeout_s=1.0,probe_budget=1)
    return compare_shadow(snapshot, **(defaults|kwargs))


def test_shadow_default_off_and_readonly_dual_track_over_actual_bank(tmp_path):
    path=tmp_path/"bank.sqlite"
    with closing(Database(path)) as bank:
        bank.ensure_schema()
        ensure_default_banks(bank)
        service=MemoryService(bank,EventBus())
        rows=[service.propose_memory(MemoryProposeIn(content="synthetic lamp",bank_id=b))
              for b in ("personal","projects")]
    before=sha256(path.read_bytes()).hexdigest()
    with closing(Database(path,startup_read_only=True)) as readonly:
        with readonly.exclusive() as conn:
            assert conn.execute("PRAGMA query_only").fetchone()[0]==1
            with pytest.raises(sqlite3.OperationalError):
                conn.execute("UPDATE memories SET version=version+1")
            loaded=tuple(Candidate(r["id"],r["bank_id"],r["content"],CURRENT)
                         for r in conn.execute("SELECT id,bank_id,content FROM memories"))
        p=PreferenceRecord("p","root",SCOPE,"detail","brief","user_statement",True,AT)
        snapshot=ShadowSnapshot(SCOPE,"1","1",loaded,(p,))
        def must_not_run():
            raise AssertionError("default disabled paths may not start")
        assert shadow(snapshot,enabled=False,current_revisions=must_not_run) is None
        result=shadow(snapshot)
        assert result.baseline.retrieved==result.candidate.retrieved==(rows[0].id,)
        assert result.candidate.decision is Action.VERIFY and result.candidate.preference_status=="declared"
        assert result.baseline.preference_status=="disabled"
    assert sha256(path.read_bytes()).hexdigest()==before


def test_shadow_candidate_failure_and_timeout_do_not_disturb_baseline():
    snapshot=ShadowSnapshot(SCOPE,"1","1",(Candidate("one","personal","synthetic lamp",CURRENT),))
    def failed(_):
        raise RuntimeError("secret diagnostic")
    result=shadow(snapshot,candidate_channels={"failed":failed})
    assert result.baseline.retrieved==("one",) and result.candidate is None
    assert result.candidate_state=="candidate_failed" and "secret" not in repr(result)
    elapsed=[0.0]
    def slow(_):
        elapsed[0]=2.0
        return ["one"]
    result=shadow(snapshot,candidate_channels={"slow":slow},clock=lambda:elapsed[0])
    assert result.baseline.retrieved==("one",) and result.candidate_state=="timeout"


@pytest.mark.parametrize("change",["grant","revision"])
def test_shadow_real_grant_revocation_and_stale_revision_block_disclosure(tmp_path,change):
    with closing(Database(tmp_path/"bank.sqlite")) as bank:
        bank.ensure_schema()
        register_agent(bank,agent_id=SCOPE.subject)
        token=issue_grant(bank,SCOPE.subject,permissions=["memory.read"],banks=["personal"])["agent_token"]
        grant=authenticate_agent(bank,SCOPE.subject,token)
        identity=f"{grant.id}:{grant.revision}"
        data=["1"]
        entered,released=Event(),Event()
        def current():
            try:
                now=authenticate_agent(bank,SCOPE.subject,token)
            except AgentAccessError:
                return None
            return (f"{now.id}:{now.revision}",data[0])

        def blocked(rows):
            entered.set()
            assert released.wait(5)
            return [r.ref for r in rows]

        snapshot=ShadowSnapshot(SCOPE,identity,"1",(Candidate("one","personal","synthetic lamp",CURRENT),))
        with ThreadPoolExecutor(max_workers=1) as pool:
            running=pool.submit(shadow,snapshot,current_revisions=current,candidate_channels={"shadow":blocked})
            try:
                assert entered.wait(5)
                if change=="grant":
                    revoke_grant(bank,SCOPE.subject)
                else:
                    data[0]="2"
            finally:
                released.set()
            assert running.result(timeout=5) is None


def test_watermark_lease_is_checked_in_same_transaction_as_effect(tmp_path, monkeypatch):
    path=tmp_path/"bank.sqlite"
    with closing(Database(path)) as parent, closing(Database(path)) as takeover:
        old=WorkerLeaseManager(parent).acquire(worker_id="old")
        store=ConsumerWatermarkStore(parent)
        manager=WorkerLeaseManager(takeover)
        first=parent.transaction
        @contextmanager
        def switch_before_write():
            manager.acquire(worker_id="new")
            with first() as conn:
                yield conn
        with monkeypatch.context() as m:
            m.setattr(parent,"transaction",switch_before_write)
            with pytest.raises(FencingError):
                store.apply_effect_with_watermark(consumer="utility",event_id="x",effect_payload={},next_position=1,
                                                 fencing_token=old["fencing_token"],expected_generation=old["generation"])
        assert store.effect_count("utility")==store.get_watermark("utility")==0
        lease=manager.get()
        for idx in range(2):
            outcome=store.apply_effect_with_watermark(consumer="utility",event_id="x",effect_payload={},next_position=1,
                                                      fencing_token=lease["fencing_token"],expected_generation=lease["generation"])
            assert outcome["deduped"]==bool(idx)
        assert store.effect_count("utility")==store.get_watermark("utility")==1


def test_shadow_foreign_and_old_candidates_never_reach_channel():
    old=TimeInterval(AT-timedelta(days=1),AT)
    fixture=(Candidate("one","personal","synthetic lamp",CURRENT),
             Candidate("past","personal","synthetic lamp",old),
             Candidate("foreign","projects","synthetic lamp",CURRENT))
    snapshot=ShadowSnapshot(SCOPE,"1","1",fixture)
    def checked(rows):
        assert tuple(r.ref for r in rows)==("one",)
        return ["foreign","past","one"]
    result=shadow(snapshot,candidate_channels={"checked":checked})
    assert result.candidate.retrieved==("one",)
