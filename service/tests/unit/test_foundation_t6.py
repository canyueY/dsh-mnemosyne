"""Foundation behavior guards; isolated Banks, no threshold tuning."""
from copy import deepcopy
import json
import pytest
from test_consolidation_round import service
from cognitive_memory.domain.models import MemoryProposeIn, MemoryUpdateIn, SearchQuery
from cognitive_memory.retrieval.scoring import score_memory
from cognitive_memory.retrieval.pipeline import _rank
from cognitive_memory.cognition.schema_evolution import evolve_schema
from cognitive_memory.cognition.feedback_learning import apply_feedback_learning

@pytest.mark.parametrize('weights,key',[
    ({'r':0,'t':0,'s':0,'e':0},None),
    ({'r':1,'t':0,'s':0,'e':0},'R'),
    ({'r':0,'t':1,'s':0,'e':0},'T'),
    ({'r':0,'t':0,'s':1,'e':0},'S'),
    ({'r':0,'t':0,'s':0,'e':1},'E')])
def test_score_weight_boundaries_and_stable_ties(service,weights,key):
    a=service.propose_memory(MemoryProposeIn(content='coffee'))
    b=service.propose_memory(MemoryProposeIn(content='coffee'))
    score=score_memory(a,'coffee',weights=weights)
    assert score['total']==(score[key] if key else 0)
    assert [m.id for m,_ in _rank([b,a],'coffee',mode='current')]==[b.id,a.id]

@pytest.mark.parametrize('index',range(5))
def test_correction_twice_suppresses_old_values(service,index):
    old=service.propose_memory(MemoryProposeIn(content=f'correction{index} old'))
    service.update_memory(old.id,MemoryUpdateIn(status='superseded'))
    middle=service.propose_memory(MemoryProposeIn(content=f'correction{index} middle'))
    service.update_memory(middle.id,MemoryUpdateIn(status='superseded'))
    latest=service.propose_memory(MemoryProposeIn(content=f'correction{index} latest'))
    hits=service.search(SearchQuery(query=f'correction{index}',mode='current',limit=5))
    assert [m.id for m in hits]==[latest.id]
    historical=service.get_memory(old.id)
    assert historical['content'].endswith('old') and historical['status']=='superseded'

@pytest.mark.parametrize('support,counter,applicability,mode',[
    (['s'],[],None,'assimilation'),(['s'],[],{'scope':['new']},'accommodation'),
    (['s'],['c'],None,'conflict'),(['s','s2'],['c'],None,'accommodation'),
    ([],[],None,'assimilation')])
def test_schema_paths_dry_run_do_not_write(service,support,counter,applicability,mode):
    sid=service.store_cognitive_schema({'name':'guard','type':'CONTEXTUAL','state':'PROPOSED',
                                     'evidence':{'supporting':[],'counter':[]},'confidence':None})
    before=deepcopy(service.get_cognitive_schema(sid))
    out=evolve_schema(service,sid,supporting=support,counter=counter,applicability=applicability,confirm=False)
    assert out['dry_run'] and out['mode']==mode
    assert service.get_cognitive_schema(sid)==before

@pytest.mark.parametrize('source,extra',[
    ('user_explicit',{'useful':True}),('user_explicit',{'incorrect':True}),
    ('outcome',{'outcome':'success'}),('outcome',{'outcome':'failure'}),
    ('self_eval',{'self_score':1})])
def test_feedback_confidence_freeze(service,source,extra):
    m=service.propose_memory(MemoryProposeIn(content='guard preference',confidence=.42))
    out=apply_feedback_learning(service,m.id,source=source,**extra)
    assert out['plan']['confidence_delta']==0
    assert service.get_memory(m.id)['confidence']==.42
    assert service.get_memory(m.id)['status']=='candidate'

@pytest.mark.parametrize('metadata',[{}, {'force_activate':True},{'epistemic':'generated'},
                                      {'from_user':True},{'useful_feedback_count':999}])
def test_no_evidence_activation_guard(service,metadata):
    m=service.propose_memory(MemoryProposeIn(content='unverified guard',status='active',metadata=metadata))
    assert m.status.value=='candidate'
    from cognitive_memory.core.service import ConflictError
    with pytest.raises(ConflictError):
        service.update_memory(m.id,MemoryUpdateIn(status='active'))
    assert service.get_memory(m.id)['status']=='candidate'

@pytest.mark.parametrize('text',['{','null','{"scenes":{}}'])
def test_corrupt_scene_file_falls_back(tmp_path,monkeypatch,text):
    from cognitive_memory.retrieval.scene import resolve_scene
    path=tmp_path/'scene.json'; path.write_text(text)
    monkeypatch.setenv('MNEMOSYNE_SCENE_CONFIG',str(path))
    assert resolve_scene('kitchen')==(None,'invalid_scene')
    assert resolve_scene(None)==(None,None)

@pytest.mark.parametrize('mode,expiry,expected',[
    ('current','2000-01-01T00:00:00Z',.25),
    ('current','2099-01-01T00:00:00Z',1.0),
    ('historical','2000-01-01T00:00:00Z',1.15),
    ('historical','2099-01-01T00:00:00Z',.85),
    ('any','2000-01-01T00:00:00Z',1.0)])
def test_time_score_boundaries(mode,expiry,expected):
    from cognitive_memory.domain.spatiotemporal import spatiotemporal_score
    from datetime import datetime,timezone
    assert spatiotemporal_score({},expires_at=expiry,mode=mode,
        now=datetime(2026,11,27,tzinfo=timezone.utc))==expected

@pytest.mark.parametrize('index',range(5))
def test_correction_preserves_observation_but_suppresses_working_copy(service,index):
    from cognitive_memory.domain.models import ObservationIn
    obs=service.capture_observation(ObservationIn(source_kind='user_statement',content=f'origin{index} old location'))
    derived=service.propose_memory(MemoryProposeIn(content=f'origin{index} old location',source_ids=[obs.id]))
    service.update_memory(derived.id,MemoryUpdateIn(status='invalidated'))
    current=service.search(SearchQuery(query=f'origin{index}',mode='current'))
    assert not current
    with service.db.exclusive() as conn:
        assert conn.execute('SELECT content FROM observations WHERE id=?',(obs.id,)).fetchone()[0].endswith('old location')
