"""Build immutable candidate artifacts, deploy a wheel on an isolated Bank, restore and restart.
No production discovery, no default Bank, no source imports in the deployed process.
"""
from pathlib import Path
import hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time,urllib.request,zipfile,tarfile

ROOT=Path(__file__).resolve().parents[2]
HOST=next(p for p in ROOT.parents if (p/'tools/amadeus_workspace_server.py').is_file())
OUT=Path(__file__).resolve().parent/'release'
OUT.mkdir(exist_ok=True)
RESUME=os.environ.get('MNEMOSYNE_RELEASE_WORK')
WORK=Path(RESUME).resolve() if RESUME else Path(tempfile.mkdtemp(prefix='mnemosyne-foundation-release-'))
BUILDER=Path(os.environ['TEMP'])/'mnemosyne-k2-stage/builder-venv/Scripts/python.exe'
ENV=os.environ.copy()
for k in list(ENV):
 if k.startswith(('DSH_MEMORY_','MNEMOSYNE_')) or k=='PYTHONPATH':ENV.pop(k,None)
ENV['PYTHONIOENCODING']='utf-8'
ENV['npm_config_cache']=str(WORK/'npm-cache')
def run(args,cwd=WORK,env=None,name='command'):
 p=subprocess.run([str(a) for a in args],cwd=cwd,env=env or ENV,capture_output=True,timeout=300)
 (OUT/(name+'.log')).write_bytes(p.stdout+p.stderr)
 if p.returncode:raise RuntimeError(f'{name} failed ({p.returncode}); see log')
 return p.stdout.decode('utf-8',errors='replace')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
receipt={'production_accessed':False,'actual_deployed':False,'isolated_deployed':False,'work':str(WORK),'ready_for_production':False}
process=None;log=None;last_port=None
try:
 if RESUME:
  source=json.loads((OUT/'source-manifest.json').read_text(encoding='utf-8'))
  for relative,digest in source.items():assert sha(ROOT/relative)==digest
  artifacts=OUT/'artifacts';wheel=next(artifacts.glob('*.whl'));npm=next(artifacts.glob('*.tgz'))
  py=WORK/'venv/Scripts/python.exe';plugin=WORK/'plugin/package/src/index.js'
  installed=json.loads((OUT/'installed-origin.log').read_text(encoding='utf-8'))['path']
 else:
  source={p.relative_to(ROOT).as_posix():sha(p) for folder in ['service/src','src'] for p in (ROOT/folder).rglob('*')
          if p.is_file() and '__pycache__' not in p.parts}
  (OUT/'source-manifest.json').write_text(json.dumps(source,indent=2),encoding='utf-8')
  artifacts=OUT/'artifacts';artifacts.mkdir(exist_ok=True)
  run([BUILDER,'-m','build','--wheel','--no-isolation','--outdir',artifacts],cwd=ROOT/'service',name='build-wheel')
  package_root=WORK/'npm-source';package_root.mkdir()
  # Pack a frozen distribution tree, not transient test Banks under service/.
  for relative in ['src','scripts','dsh','service/src','service/scripts','service/schemas','service/manifest',
                   'service/sdk-ts/dist','service/pyproject.toml','service/README.md',
                   'package.json','dsh.plugin.json','cordis.patch.yml','README.md','CHANGELOG.md',
                   'MIGRATION_2.0.md','DSH_INTEGRATION.md','LICENSE','NOTICE','THIRD_PARTY_NOTICES.md']:
   source_path=ROOT/relative;dest=package_root/relative
   if source_path.is_dir():
    shutil.copytree(source_path,dest,ignore=shutil.ignore_patterns('__pycache__','*.pyc','node_modules'))
   elif source_path.is_file():
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source_path,dest)
  run([shutil.which('npm.cmd'),'pack','--json','--pack-destination',artifacts],cwd=package_root,name='build-npm')
  wheel=next(artifacts.glob('*.whl'));npm=next(artifacts.glob('*.tgz'))
  with zipfile.ZipFile(wheel) as z:
   assert 'cognitive_memory/resources/retrieval-scenes.json' in z.namelist()
   for name in ['cognition/consolidation_round.py','core/service.py','retrieval/scene.py','resources/retrieval-scenes.json']:
    assert z.read('cognitive_memory/'+name)==(ROOT/'service/src/cognitive_memory'/name).read_bytes()
  with tarfile.open(npm) as z:
   members=z.getmembers()
   assert not any('/.venv/' in x.name or x.name.endswith('/memory.db') or '/runtime/token' in x.name for x in members)
   extract=WORK/'plugin';extract.mkdir()
   for m in members:
    if not (extract/m.name).resolve().is_relative_to(extract.resolve()) or m.issym() or m.islnk():
     raise RuntimeError('unsafe archive member')
   z.extractall(extract)
  plugin=extract/'package/src/index.js'
  run([sys.executable,'-m','venv',WORK/'venv'],name='create-venv')
  py=WORK/'venv/Scripts/python.exe'
  run([py,'-m','pip','install','--no-index','--find-links',OUT/'wheelhouse',str(wheel),'pytest'],name='install-wheel')
  freeze=run([py,'-m','pip','freeze'],name='runtime-lock')
  (OUT/'runtime-requirements.lock').write_text(freeze,encoding='utf-8')
  installed=json.loads(run([py,'-c',"import cognitive_memory,json;print(json.dumps({'path':list(cognitive_memory.__path__)[0]}))"],name='installed-origin'))['path']
  assert Path(installed).is_relative_to(WORK/'venv')
  tests=WORK/'tests';shutil.copytree(ROOT/'service/tests',tests,ignore=shutil.ignore_patterns('__pycache__'))
  testfiles=['unit/test_foundation_t6.py','unit/test_activation_reclassification_guard.py','unit/test_consolidation_round.py',
   'unit/test_consolidation_discard.py','unit/test_theory_loops.py','unit/test_kitchen_matrix.py',
   'unit/test_scene_ranking.py','unit/test_retrieve_contract_http.py','unit/test_restore_existing_wal.py',
   'unit/test_startup_read_only.py','unit/test_phase4_migration.py','unit/test_migration_engine.py']
  testfiles=[str(tests/x) for x in testfiles if (tests/x).is_file()]
  run([py,'-m','pytest',*testfiles,'-q','-p','no:cacheprovider','-o','pythonpath=',f'--junitxml={OUT / "wheel-tests.xml"}'],name='wheel-tests')
 bank=WORK/'bank';secret=WORK/'stage-credentials.json'
 seed=WORK/'seed.py'
 seed.write_text('''import json,sys
from pathlib import Path
from cognitive_memory.bootstrap import build_context
from cognitive_memory.domain.models import MemoryProposeIn
from cognitive_memory.identity.grants import register_agent,issue_grant
from cognitive_memory.scenario.store import ScenarioStore
c=build_context(data_dir=sys.argv[1],token="isolated-foundation-token")
s=ScenarioStore(c.db)
register_agent(c.db,agent_id="stage-agent",display_name="stage")
t=issue_grant(c.db,"stage-agent",permissions=["memory.read"],banks=["personal"])["agent_token"]
sc=s.create_scenario(name="stage",owner="stage-agent",status="active")["scenario"]["id"]
tid=s.create_task_context(principal="stage-agent",scenario_id=sc,allowed_banks=["personal"])["task_context"]["id"]
for text in ["stage kitchen pan 铁锅", "stage kitchen pan 汽车"]:
 m=c.service.propose_memory(MemoryProposeIn(content=text))
 s.add_membership(sc,m.id,object_kind="Memory",status="confirmed")
Path(sys.argv[2]).write_text(json.dumps({"agent":"stage-agent","agent_token":t,"task":tid}),encoding="utf-8")
c.db.close()
''',encoding='utf-8')
 run([py,seed,bank,secret],name='seed-stage')
 creds=json.loads(secret.read_text(encoding='utf-8'))
 node_env={**ENV,'DSH_MEMORY_TOKEN':'isolated-foundation-token'}
 def start(target,extra=()):
  global process,log,last_port
  old_meta=target/'runtime/service.json'
  old_instance=json.loads(old_meta.read_text(encoding='utf-8')).get('instance_id') if old_meta.is_file() else None
  log=(OUT/'stage.log').open('ab')
  process=subprocess.Popen([str(py),'-m','cognitive_memory.main','--host','127.0.0.1','--port','0','--data-dir',str(target),*extra],cwd=WORK,env=node_env,stdout=log,stderr=subprocess.STDOUT)
  meta=target/'runtime/service.json'
  for _ in range(150):
   if process.poll() is not None:raise RuntimeError('stage failed to start')
   if meta.is_file():
    m=json.loads(meta.read_text(encoding='utf-8'))
    if m.get('instance_id') != old_instance and m.get('port'):
     receipt['launcher_pid']=process.pid;receipt['runtime_pid']=m.get('pid')
     last_port=int(m['port'])
     return f'http://127.0.0.1:{m["port"]}'
   time.sleep(.2)
  raise RuntimeError('stage timeout')
 def stop():
  global process,log
  if process and process.poll() is None:
   process.terminate()
   try:process.wait(10)
   except subprocess.TimeoutExpired:process.kill();process.wait()
  if log:log.close();log=None
  if last_port:
   for _ in range(50):
    try:
     with socket.create_connection(('127.0.0.1',last_port),timeout=.1):pass
    except OSError:break
    time.sleep(.1)
   else:raise RuntimeError('isolated service port still open after stop')
 def request(base,path,body=None):
  h={'Content-Type':'application/json','X-Agent-Id':creds['agent'],'X-Agent-Token':creds['agent_token']}
  req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers=h)
  with urllib.request.urlopen(req,timeout=20) as r:return json.load(r)
 base=start(bank,('--no-dispatcher',))
 body={'query':'stage kitchen pan','force':True,'limit':1,'scene_id':'kitchen','scene_version':'kitchen-v1','task_context_id':creds['task']}
 found=request(base,'/api/v1/retrieve',body)
 assert found['context_usable'] and '铁锅' in found['brief']
 blocked=request(base,'/api/v1/retrieve',{**body,'token_budget':0})
 assert blocked['status']=='CONTEXT_UNAVAILABLE' and blocked['context_usable'] is False and blocked['count']==0
 tools=Path(os.environ['TEMP'])/'mnemosyne-k3-dsh'
 probe=WORK/'foundation-probe.mjs'
 code=(tools/'probe.mjs').read_text(encoding='utf-8').replace("scene_id: 'kitchen-v1'","scene_id: 'kitchen'")
 code=code.replace("import { Context } from '@deepseek-ai/cordis';", "import {createRequire} from 'node:module';\nconst req=createRequire("+json.dumps((tools/'probe.mjs').as_uri())+");\nconst {Context}=await import(pathToFileURL(req.resolve('@deepseek-ai/cordis')).href);")
 code=code.replace("import ToolRuntime from '@deepseek-ai/dsh-tools';", "const {default:ToolRuntime}=await import(pathToFileURL(req.resolve('@deepseek-ai/dsh-tools')).href);")
 code=code.replace("import { ToolCallId } from '@deepseek-ai/dsh-llm/brand';", "const {ToolCallId}=await import(pathToFileURL(req.resolve('@deepseek-ai/dsh-llm/brand')).href);")
 code=code.replace('dispose();',"if (retrieved.isError || !retrieved.value?.context_usable || !retrieved.value?.brief?.includes('铁锅')) throw new Error('packed tool retrieval failed');\ndispose();")
 probe.write_text(code,encoding='utf-8')
 penv={**ENV,'K3_BASE':base,'K3_TOKEN':'isolated-foundation-token','K3_PLUGIN':str(plugin),
       'DSH_TOOLS_PATH':str(tools/'node_modules/@deepseek-ai/dsh-tools/lib/index.js')}
 packed=json.loads(run(['node',probe],cwd=tools,env=penv,name='real-toolruntime'))
 assert packed['ok']
 # The actual Workspace BFF route, not a direct client call.
 ws=WORK/'workspace_probe.py'
 ws.write_text('''import sys,json,os
sys.path.insert(0,sys.argv[1])
from fastapi.testclient import TestClient
from amadeus_workspace_server import create_app
c=TestClient(create_app())
secret=json.load(open(sys.argv[2],encoding="utf-8"))
headers={"X-Agent-Id":secret["agent"],"X-Agent-Token":secret["agent_token"],"X-Task-Context-Id":secret["task"]}
body={"query":"stage kitchen pan","force":True,"limit":1,"scene_id":"kitchen"}
r=c.post("/api/v1/retrieve",headers=headers,json=body);a=r.json()
assert r.status_code==200 and a["context_usable"] and "铁锅" in a["brief"],a
del headers["X-Task-Context-Id"]
d=c.post("/api/v1/retrieve",headers=headers,json=body).json()
assert d["detail"]=="scenario_required" and not d["context_usable"]
print(json.dumps({"route_ok":True,"missing_context_denied":True}))
''',encoding='utf-8')
 wenv={**ENV,'MNEMOSYNE_BANK_URL':base,'MNEMOSYNE_RUNTIME_DIR':str(WORK/'workspace-runtime')}
 wsresult=json.loads(run([HOST/'.venv/Scripts/python.exe',ws,HOST/'tools',secret],env=wenv,name='workspace-bff'))
 stop()
 backup=json.loads(run([py,'-m','cognitive_memory.cli','--data-dir',bank,'backup','-o',WORK/'backups'],name='backup'))
 restored=WORK/'restored'
 run([py,'-m','cognitive_memory.cli','--data-dir',restored,'restore',backup['package']],name='restore')
 # Restored runtime has old metadata; start checks PID, not stale service.json existence.
 restored_base=start(restored)  # worker enabled on restored clone
 after=request(restored_base,'/api/v1/retrieve',body)
 assert after['brief']==found['brief'] and after['items'][0]['id']==found['items'][0]['id']
 for _ in range(150):
  health_req=urllib.request.Request(restored_base+'/api/v1/health',headers={'Authorization':'Bearer isolated-foundation-token'})
  with urllib.request.urlopen(health_req,timeout=10) as response:healthy=json.load(response)
  if healthy.get('ok'):break
  time.sleep(.2)
 assert healthy.get('ok'), {k:healthy.get(k) for k in ['overall','outbox_pending']}
 receipt['worker_enabled_health']={k:healthy.get(k) for k in ['ok','overall','outbox_pending']}
 stop()
 invalid=WORK/'not-a-directory';invalid.write_text('invalid target')
 bad=subprocess.run([str(py),'-m','cognitive_memory.main','--data-dir',str(invalid)],cwd=WORK,env=node_env,capture_output=True,timeout=20)
 assert bad.returncode!=0
 resumed_base=start(restored,('--no-dispatcher',))
 assert request(resumed_base,'/api/v1/retrieve',body)['brief']==found['brief']
 stop()
 for path,digest in source.items():assert sha(ROOT/path)==digest,'source drift: '+path
 receipt.update({'artifacts':{wheel.name:sha(wheel),npm.name:sha(npm)},'installed_origin':installed,
   'isolated_deployed':True,'stage_retrieve':'FOUND','budget_contract':'passed','real_dsh_tools':packed['ok'],
   'workspace_bff':wsresult,'backup_restore':'same ID and brief, authorization retained',
   'restored_clone_worker_start':'passed','bad_config_exit':bad.returncode,'restart_after_failure':'passed',
   'processes_stopped':True,'source_drift':False,'release_acceptance':'isolated_passed',
   'limitations':['No production target or model session','Bad-config recovery and backup restoration tested; no claim of arbitrary schema downgrade']})
except Exception as exc:
 receipt['error']=str(exc);raise
finally:
 if process and process.poll() is None:
  process.terminate()
  try:process.wait(10)
  except subprocess.TimeoutExpired:process.kill();process.wait()
 if log:log.close()
 (OUT/'release-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(receipt,ensure_ascii=True))
