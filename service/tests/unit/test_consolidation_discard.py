from datetime import datetime, timedelta, timezone
from copy import deepcopy
import pytest

from test_consolidation_round import service, preview, apply, state
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn
from cognitive_memory.cognition import consolidation_round as rounds
from cognitive_memory.core.service import ConflictError

def shallow(service, days=201, bank='personal', formal=False):
    return service.propose_memory(MemoryProposeIn(content='临时线索',bank_id=bank,
        metadata={'shallow_memory':{'captured_at':(datetime.now(timezone.utc)-timedelta(days=days)).isoformat(),
                                    'formal_long_term':formal}})).id

def test_discard_round_and_rollback(service):
    mid=shallow(service)
    before=state(service,mid)
    plan=preview(service)
    assert [x['memory_id'] for x in plan['planned_discards']]==[mid]
    assert state(service,mid)==before
    receipt=apply(service,plan)
    assert receipt['status_counts']=={'discarded':1}
    assert service.get_memory(mid)['status']=='superseded'
    assert apply(service,plan)['results']==receipt['results']
    rounds._rollback_batch(service,plan['round_id'],confirm=plan['round_id'])
    assert state(service,mid)==before

@pytest.mark.parametrize('days,formal,bank',[(199,False,'personal'),(200,True,'personal'),(201,False,'projects')])
def test_only_existing_policy_eligible_candidates(service,days,formal,bank):
    shallow(service,days,bank,formal)
    assert preview(service)['planned_discards']==[]

def test_changed_discard_is_skipped(service):
    mid=shallow(service); plan=preview(service)
    service.update_memory(mid,MemoryUpdateIn(content='用户已更新'))
    assert apply(service,plan)['skip_reasons']=={'plan_preconditions_changed':1}

def test_discard_rollback_conflict_is_atomic(service):
    ids=[shallow(service),shallow(service)]
    plan=preview(service); apply(service,plan)
    service.update_memory(ids[-1],MemoryUpdateIn(content='后续修改'))
    before={i:service.get_memory(i) for i in ids}
    with pytest.raises(ConflictError):
        rounds._rollback_batch(service,plan['round_id'],confirm=plan['round_id'])
    assert {i:service.get_memory(i) for i in ids}==before
