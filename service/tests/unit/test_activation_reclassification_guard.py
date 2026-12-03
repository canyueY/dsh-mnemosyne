import pytest
from test_theory_loops import env
from cognitive_memory.claims.store import ClaimStore
from cognitive_memory.domain.models import MemoryProposeIn,MemoryUpdateIn
from cognitive_memory.core.service import ConflictError
from tests.support import seed_evidence

@pytest.mark.parametrize('patch',[
    {'content':'我不喜欢咖啡'}, {'metadata':{'epistemic':'generated'}}])
def test_verified_old_payload_cannot_authorize_changed_payload(env,patch):
    ctx,_=env
    m=ctx.service.propose_memory(MemoryProposeIn(content='我喜欢咖啡',metadata={'epistemic':'fact'}))
    claims=ClaimStore(ctx.db)
    cid=claims.propose_from_text(m.content,source_memory_id=m.id)['claim_id']
    eid=seed_evidence(ctx.db,'evd_changed_payload')
    assert claims.attach_evidence(cid,eid)['ok']
    assert claims.submit_verified(cid,evidence_refs=[eid],actor='test')['ok']
    before=ctx.service.get_memory(m.id)
    with pytest.raises(ConflictError):
        ctx.service.update_memory(m.id,MemoryUpdateIn(status='active',**patch))
    assert ctx.service.get_memory(m.id)==before
