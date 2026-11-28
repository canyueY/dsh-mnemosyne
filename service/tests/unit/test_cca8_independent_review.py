from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from datetime import timedelta
from threading import Event

import pytest

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.cognition.cca_shadow import ShadowSnapshot
from cognitive_memory.cognition.contextual_preferences import PreferenceRecord
from cognitive_memory.retrieval.cca_hybrid import Candidate
from cognitive_memory.storage.db import Database
from cognitive_memory.strategy.fencing import WorkerLeaseManager
from cognitive_memory.strategy.watermarks import ConsumerWatermarkStore
from test_cca2_independent_review import rank
from test_cca8_shadow import AT, CURRENT, SCOPE, shadow


@pytest.mark.parametrize("fault", ["raise","over_budget"])
def test_advisory_fault_cannot_erase_primary_even_when_there_are_spare_slots(fault):
    rows=[Candidate(ref,"personal",ref,CURRENT) for ref in ("a","b","c")]
    primary={"lexical":lambda _:["a","b"]}
    def faulty(_):
        if fault=="raise":
            raise RuntimeError("optional graph unavailable")
        return ("c",)*20
    options=dict(advisory_channels=frozenset({"graph"}),limit=3)
    assert rank(rows,primary|{"graph":faulty},**options)==rank(rows,primary,limit=3)


def test_advisory_fills_only_spare_slots_and_never_observes_forbidden_or_expired_rows():
    old=TimeInterval(AT-timedelta(days=1),AT)
    rows=[Candidate(ref,bank,ref,valid) for ref,bank,valid in (
        ("a","personal",CURRENT),("b","personal",CURRENT),("c","personal",CURRENT),
        ("hidden","projects",CURRENT),("retired","personal",old),
    )]
    called=[]
    primary={"lexical":lambda _:["b","a"]}
    def advisory(snapshot):
        called.append(tuple(row.ref for row in snapshot))
        return ["a","hidden","retired","c","c","b"]
    channels=primary|{"graph":advisory}
    opts={"advisory_channels":frozenset({"graph"})}
    base=rank(rows,primary,limit=2)
    assert rank(rows,channels,limit=2,**opts)==base
    assert called==[]
    result=rank(rows,channels,limit=3,**opts)
    assert result[:2]==base and result[-1][0]=="c" and called==[("a","b","c")]


def test_retrieval_final_check_catches_object_only_revocation():
    allowed={"a","b"}
    rows=[Candidate(ref,"personal",ref,CURRENT) for ref in ("a","b")]
    def lane(_):
        allowed.remove("b")
        return ["b","a"]
    assert rank(rows,{"primary":lane},authorize=lambda row:row.ref in allowed) is None


def test_shadow_item_revocation_is_candidate_only_and_source_status_does_not_escape():
    baseline=Candidate("base","personal","synthetic lamp",CURRENT)
    candidate=Candidate("candidate","personal","extra",CURRENT)
    preference=PreferenceRecord("p","root",SCOPE,"detail","brief","user_statement",True,AT)
    snapshot=ShadowSnapshot(SCOPE,"1","1",(baseline,candidate),(preference,))
    observed=[0]
    def visibility(_):
        observed[0]+=1
        return observed[0]<3
    result=shadow(snapshot,candidate_channels={"dense":lambda _:["candidate"]},preference_visible=visibility)
    assert result.baseline.retrieved==("base",)
    assert result.candidate is None and result.candidate_state=="unavailable"


def test_shadow_late_candidate_checks_cannot_bypass_deadline():
    snapshot=ShadowSnapshot(SCOPE,"1","1",(Candidate("base","personal","synthetic lamp",CURRENT),),
                            (PreferenceRecord("p","root",SCOPE,"detail","brief","user_statement",True,AT),))
    ticks=[0.0]
    visits=[0]
    def visible(_):
        visits[0]+=1
        if visits[0]==3:
            ticks[0]=2.0
        return True
    result=shadow(snapshot,clock=lambda:ticks[0],preference_visible=visible)
    assert result.baseline.retrieved==("base",)
    assert result.candidate is None and result.candidate_state=="timeout"


def test_lease_takeover_waits_for_an_already_open_write_transaction(tmp_path,monkeypatch):
    path=tmp_path/"synthetic-bank.sqlite"
    with closing(Database(path)) as writer, closing(Database(path)) as peer:
        old=WorkerLeaseManager(writer).acquire(worker_id="old")
        other=WorkerLeaseManager(peer)
        consumer=ConsumerWatermarkStore(writer)
        entered,release,request,FencingDone=Event(),Event(),Event(),Event()
        transaction=writer.transaction
        @contextmanager
        def pause():
            with transaction() as conn:
                entered.set()
                assert release.wait(5)
                yield conn
        monkeypatch.setattr(writer,"transaction",pause)
        def renew():
            request.set()
            result=other.acquire(worker_id="new")
            FencingDone.set()
            return result
        with ThreadPoolExecutor(max_workers=2) as pool:
            first=pool.submit(consumer.apply_effect_with_watermark,consumer="utility",event_id="evt",effect_payload={},
                              next_position=1,fencing_token=old["fencing_token"],expected_generation=old["generation"])
            try:
                assert entered.wait(5)
                second=pool.submit(renew)
                assert request.wait(5)
                assert not FencingDone.wait(.05)
            finally:
                release.set()
            assert first.result(timeout=5)["ok"]
            assert second.result(timeout=5)["generation"]==old["generation"]+1
        assert consumer.effect_count("utility")==consumer.get_watermark("utility")==1
