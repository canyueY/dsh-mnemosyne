"""Live production read/retrieval acceptance; only creates a short-lived read grant and context."""
from pathlib import Path
import json,os,sys,shutil,time,urllib.request,urllib.error,hashlib
from datetime import datetime,timedelta,timezone
sys.path.insert(0,str(Path(__file__).resolve().parent))
import production_cutover as d

assert d.S['phase']=='smoke_passed'
base='http://127.0.0.1:'+str(d.S['old_meta']['port'])
result={'date':datetime.now(timezone(timedelta(hours=8))).isoformat(),
 'artifact_hashes':d.S['artifact_hashes'],'production_bank':str(d.BANK),'synthetic_facts_written':False}
for _ in range(3):
 h=d.api(base,'/api/v1/health');assert h['ok'] and h['overall'] in ['OK','WARN'];time.sleep(1)
result['health']={k:h.get(k) for k in ['ok','overall','version','outbox_pending']}
body={'query':'Mnemosyne','force':True,'limit':3}
plain=d.api(base,'/api/v1/retrieve',body)
assert plain['context_usable'] and plain['count']>0
assert set(d.S['baseline']['ids']) & {x['id'] for x in plain['items']}
unknown=d.api(base,'/api/v1/retrieve',{**body,'scene_id':'production-unknown-scene'})
assert [x['id'] for x in unknown['items']]==[x['id'] for x in plain['items']]
bad=d.api(base,'/api/v1/retrieve',{**body,'scene_id':'kitchen','scene_version':'missing-production-version'})
assert bad['detail']=='scene_version_mismatch' and bad['context_usable'] is False
empty=d.api(base,'/api/v1/retrieve',{**body,'token_budget':0})
assert empty['count']==empty['token_estimate']==0 and empty['brief']==''
assert empty['context_usable'] is empty['retrieval_ready'] is False
result['rest']={'existing_memory_continuity':True,'unknown_scene_neutral':True,'bad_version_denied':True,'budget_contract':True}
try:
 urllib.request.urlopen(urllib.request.Request(base+'/api/v1/retrieve',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'}),timeout=20)
 raise AssertionError('unauthenticated request accepted')
except urllib.error.HTTPError as e:assert e.code in [401,403];result['unauthenticated_status']=e.code

# Actual installed DSH runtime + the production profile's resolved plugin.
tools=Path(os.environ['TEMP'])/'mnemosyne-k3-dsh'
template=(d.NODE/'mnemosyne-foundation-release-2vk63i6r/foundation-probe.mjs').read_text(encoding='utf-8')
template=template.replace("query: '铁锅'","query: 'Mnemosyne'")
template=template.replace("!retrieved.value?.brief?.includes('铁锅')","!(retrieved.value?.count > 0)")
template=template.replace('brief: value.brief ?? null','brief_chars: value.brief?.length ?? 0')
probe=d.STATE/'production-dsh-probe.mjs';probe.write_text(template,encoding='utf-8')
penv={**d.ENV,'K3_BASE':base,'K3_TOKEN':(d.BANK/'runtime/token').read_text().strip(),
 'K3_PLUGIN':str(Path(d.S['dsh_profile'])/'node_modules/dsh-mnemosyne/src/index.js'),
 'DSH_TOOLS_PATH':str(tools/'node_modules/@deepseek-ai/dsh-tools/lib/index.js')}
packed=json.loads(d.run(['node',probe],'production-dsh-tools',env=penv));assert packed['ok'] and packed['health_ok']
result['dsh']={'toolruntime':True,'health':True,'retrieve':True,'profile_plugin_target':str((Path(d.S['dsh_profile'])/'node_modules/dsh-mnemosyne').resolve())}

# Temporary operational identity/container only. An expiring task allowlist
# avoids changing any existing membership, Observation, Claim or Knowledge.
agent='production-acceptance-'+d.STATE.name.rsplit('-',1)[-1]
d.api(base,'/api/v1/agents/register',{'agent_id':agent,'display_name':'Temporary deployment acceptance','metadata':{'operational_test':True}})
scenario=None
try:
 grant=d.api(base,f'/api/v1/agents/{agent}/grants',{'permissions':['memory.read'],'banks':['personal'],'expires_in_sec':300})
 scenario=d.api(base,'/api/v1/scenarios',{'name':agent,'owner':agent,'status':'active','audit_ref':str(d.STATE),'policy':{'allowed_banks':['personal']}})['scenario']['id']
 task=d.api(base,'/api/v1/task-contexts',{'principal':agent,'scenario_id':scenario,'allowed_banks':['personal'],
  'memory_allowlist':[x['id'] for x in plain['items']],
  'expires_at':(datetime.now(timezone.utc)+timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M:%SZ')})
 credentials={'agent':agent,'agent_token':grant['agent_token'],'task':task['task_context']['id']}
 secret=d.STATE/'acceptance-agent-credentials.json';secret.write_text(json.dumps(credentials),encoding='utf-8')
 workspace=d.STATE/'production-workspace-probe.py'
 workspace.write_text('''import sys,json
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from amadeus_workspace_server import create_app
c=TestClient(create_app());s=json.load(open(sys.argv[2],encoding="utf-8"))
h={"X-Agent-Id":s["agent"],"X-Agent-Token":s["agent_token"],"X-Task-Context-Id":s["task"]}
b={"query":"Mnemosyne","force":True,"limit":3,"scene_id":"kitchen"}
r=c.post("/api/v1/retrieve",headers=h,json=b);a=r.json()
assert r.status_code==200 and a["context_usable"] and a["count"]>0,(r.status_code,a.get("detail"))
del h["X-Task-Context-Id"]
r=c.post("/api/v1/retrieve",headers=h,json=b);a=r.json()
assert a["detail"]=="scenario_required" and a["context_usable"] is False
print(json.dumps({"live_bank_retrieve":True,"missing_context_denied":True}))
''',encoding='utf-8')
 result['workspace']=json.loads(d.run([d.HOST/'.venv/Scripts/python.exe',workspace,d.HOST/'tools',secret],
  'production-workspace',env={**d.ENV,'PYTHONPATH':'','MNEMOSYNE_BANK_URL':base,'MNEMOSYNE_RUNTIME_DIR':str(d.STATE/'workspace-runtime')}))
finally:
 d.api(base,f'/api/v1/agents/{agent}/revoke',{'reason':'deployment acceptance completed; temporary read grant'})
 if scenario:d.api(base,f'/api/v1/scenarios/{scenario}/status',{'status':'archived','confirm':True,'audit_ref':str(d.STATE)})
try:
 req=urllib.request.Request(base+'/api/v1/retrieve',data=json.dumps({**body,'task_context_id':credentials['task']}).encode(),
  headers={'X-Agent-Id':agent,'X-Agent-Token':credentials['agent_token'],'Content-Type':'application/json'})
 urllib.request.urlopen(req,timeout=20);raise AssertionError('revoked agent accepted')
except urllib.error.HTTPError as e:assert e.code==403;result['revocation_status']=403

bridge=d.STATE/'production-pet-probe.py'
bridge.write_text('''import sys,json
sys.path.insert(0,sys.argv[1])
from Murasame.cognitive_memory_bridge import cognitive_memory_settings,health,retrieve_memories
c=json.load(open(sys.argv[2],encoding="utf-8"));s=cognitive_memory_settings(c)
assert s["auto_start"] is False and health(c,ensure=False)["ok"]
r=retrieve_memories("Mnemosyne",c,force=True,scene_id="kitchen")
assert r["context_usable"] and r["count"]>0
print(json.dumps({"configured_service":str(s["service_root"]),"live_retrieve":True,"explicit_scene":True}))
''',encoding='utf-8')
result['pet_bridge']=json.loads(d.run([d.HOST/'.venv/Scripts/python.exe',bridge,d.HOST,d.HOST/'config.json'],
 'production-pet-bridge',env={**d.ENV,'PYTHONPATH':''}))
(d.STATE/'production-acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
d.S['live_acceptance']=result;d.save()
print(json.dumps(result,ensure_ascii=False))
