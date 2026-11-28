"""T3 discard demonstration exclusively on an isolated temporary Bank."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from hashlib import sha256
from datetime import datetime,timedelta,timezone
import json,sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'service/src'))
from cognitive_memory.storage.db import Database
from cognitive_memory.core.service import MemoryService
from cognitive_memory.events.bus import EventBus
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.memory.banks import ensure_default_banks
from cognitive_memory.cognition.consolidation_round import preview,apply,rollback

def business(m):return {k:v for k,v in m.items() if k not in {'version','updated_at'}}
with TemporaryDirectory(prefix='mnemosyne-discard-', ignore_cleanup_errors=True) as temp:
 path=Path(temp)/'bank.db'
 with closing(Database(path)) as db:
  db.ensure_schema();ensure_default_banks(db)
  svc=MemoryService(db,EventBus())
  m=svc.propose_memory(MemoryProposeIn(content='合成浅层旧线索',metadata={'shallow_memory':{
    'captured_at':(datetime.now(timezone.utc)-timedelta(days=201)).isoformat(),'formal_long_term':False}}))
  before=business(svc.get_memory(m.id))
 oldhash=sha256(path.read_bytes()).hexdigest()
 with closing(Database(path,startup_read_only=True)) as db:
  plan=preview(MemoryService(db,EventBus()),bank='personal',limit=8,timeout=20,fail_limit=2,max_attempts=3)
 assert sha256(path.read_bytes()).hexdigest()==oldhash
 with closing(Database(path)) as db:
  svc=MemoryService(db,EventBus()); receipt=apply(svc,plan,confirm=plan['round_id'])
  assert svc.get_memory(m.id)['status']=='superseded'
  reverse=rollback(svc,plan['round_id'],confirm=plan['round_id'])
  assert business(svc.get_memory(m.id))==before
 report={'dry_run_zero_write':True,'before_sha256':oldhash,'planned_discards':plan['planned_discards'],
         'status_counts':receipt['status_counts'],'rollback_business_equal':True,
         'restored_version':svc.get_memory(m.id)['version'],'rollback':reverse['rollback'],
         'production_accessed':False}
 (Path(__file__).resolve().parent/'t3-discard-rehearsal.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(report,ensure_ascii=True))
