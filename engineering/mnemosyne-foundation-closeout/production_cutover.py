"""Explicit production deployment operations; uses the accepted release, never builds it."""
from pathlib import Path
import hashlib,json,os,shutil,sqlite3,subprocess,sys,tarfile,time,urllib.request,socket,re

HERE=Path(__file__).resolve().parent
MODE=sys.argv[1] if len(sys.argv)>1 else ''
REL=HERE/'release'
STATE=HERE if (HERE/'deployment-state.json').exists() else Path(json.loads((REL/'production-state-pointer.json').read_text(encoding='utf-8'))['directory'])
S=json.loads((STATE/'deployment-state.json').read_text(encoding='utf-8'))
HOST=Path(S['host']);NODE=Path(S['node']);BANK=Path(S['bank'])
REL=NODE/'engineering/mnemosyne-foundation-closeout/release'
ENV={k:v for k,v in os.environ.items() if not k.startswith(('DSH_MEMORY_','MNEMOSYNE_')) and k!='PYTHONPATH'}
ENV['PYTHONIOENCODING']='utf-8'
if S.get('runtime_site'):ENV['PYTHONPATH']=S['runtime_site']
def save(): (STATE/'deployment-state.json').write_text(json.dumps(S,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,name,cwd=STATE,env=None):
 p=subprocess.run([str(x) for x in args],cwd=cwd,env=env or ENV,capture_output=True,timeout=300)
 (STATE/(name+'.log')).write_bytes(p.stdout+p.stderr)
 assert p.returncode==0,f'{name}: exit {p.returncode}; see protected deployment log'
 return p.stdout.decode('utf-8',errors='replace')
def api(base,path,body=None,token=None):
 req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={
  'Authorization':'Bearer '+(token or (BANK/'runtime/token').read_text().strip()),'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=40) as r:return json.load(r)
def inspect_db(path):
 with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as c:
  assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
  return {'schema':[x[0] for x in c.execute('SELECT id FROM schema_migrations ORDER BY id')],
   'counts':{t:c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ['memories','observations','claims']}}
def stop_current(bank,expected=None):
 import ctypes
 from ctypes import wintypes
 m=json.loads((bank/'runtime/service.json').read_text())
 if expected:assert m['instance_id']==expected['instance_id'],'service instance changed; stop refused'
 try:
  with socket.create_connection(('127.0.0.1',int(m['port'])),timeout=.2):pass
 except OSError:return m
 owners=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',
  f'@((Get-NetTCPConnection -State Listen -LocalPort {int(m["port"])} -ErrorAction Stop).OwningProcess) | ConvertTo-Json -Compress'],text=True))
 if isinstance(owners,int):owners=[owners]
 assert int(m['pid']) in owners,'service metadata PID does not own its advertised listening port'
 # Only the node advertised by this explicitly selected Bank is terminated.
 k=ctypes.WinDLL('kernel32',use_last_error=True)
 k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE
 k.TerminateProcess.argtypes=[wintypes.HANDLE,wintypes.UINT];k.CloseHandle.argtypes=[wintypes.HANDLE]
 handle=k.OpenProcess(1,False,int(m['pid']))
 if not handle:
  try:
   with socket.create_connection(('127.0.0.1',m['port']),timeout=.2):pass
  except OSError:return m
  raise RuntimeError('selected Node is alive but cannot be controlled')
 try:assert k.TerminateProcess(handle,0),'cannot stop selected Node'
 finally:k.CloseHandle(handle)
 for _ in range(100):
  try:
   with socket.create_connection(('127.0.0.1',m['port']),timeout=.1):pass
  except OSError:return m
  time.sleep(.1)
 raise RuntimeError('selected Node did not stop')
def start(bank,port,python,service=None,name='runtime',no_worker=False):
 env=ENV.copy();env['DSH_MEMORY_TOKEN']=(BANK/'runtime/token').read_text().strip()
 cfg=json.loads((HOST/'config.json').read_text(encoding='utf-8-sig'))['cognitive_memory']
 env['DSH_MEMORY_SPATIOTEMPORAL']='1' if cfg.get('spatiotemporal',{}).get('enable',True) else '0'
 emo=cfg.get('emotion_memory',{})
 for key,flag in [('DSH_MEMORY_EMOTION','enable'),('DSH_MEMORY_EMOTION_WRITE','write_enabled'),('DSH_MEMORY_EMOTION_RETRIEVAL','retrieval_enabled')]:env[key]='1' if emo.get(flag,False) else '0'
 env['DSH_MEMORY_EMOTION_SHADOW']='0' if emo.get('shadow_only') is False else '1'
 if service:
  env['PYTHONPATH']=str(Path(service)/'src');env['MNEMOSYNE_SHALLOW_POLICY']=str(Path(service)/'src/cognitive_memory/resources/shallow-memory.json')
 args=[str(python),'-m','cognitive_memory.main','--host','127.0.0.1','--port',str(port),'--data-dir',str(bank)]
 if S.get('runtime_site') and service is None:
  args.insert(1,'-S');env['PYTHONPATH']=S['runtime_site']
 if no_worker:args.append('--no-dispatcher')
 old=json.loads((bank/'runtime/service.json').read_text()).get('instance_id') if (bank/'runtime/service.json').exists() else None
 log=open(STATE/(name+'.log'),'ab')
 flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 p=subprocess.Popen(args,cwd=STATE,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=flags);log.close()
 for _ in range(200):
  if p.poll() is not None:raise RuntimeError(name+' exited; inspect deployment log')
  try:
   m=json.loads((bank/'runtime/service.json').read_text())
   if m.get('instance_id')!=old and m.get('port'):
    base='http://127.0.0.1:'+str(m['port']);api(base,'/api/v1/health');return p,m,base
  except (OSError,ValueError):pass
  time.sleep(.2)
 raise RuntimeError(name+' startup timeout')

if MODE in ['retarget','verify-runtime']:
 assert S['phase']=='rolled_back'
 target=STATE/'accepted-release/runtime-py311'
 target.mkdir(exist_ok=True)
 if MODE=='retarget':
  run([S['old_python'],'-m','pip','install','--target',target,'--no-index','--find-links',REL/'wheelhouse',
   '-r',STATE/'accepted-release/requirements.lock',next((STATE/'accepted-release').glob('*.whl'))],'install-py311-exact-lock')
 S['new_python']=S['old_python'];S['runtime_site']=str(target)
 ENV['PYTHONPATH']=str(target);save()
 origin=run([S['new_python'],'-S','-c','import cognitive_memory,pydantic_core,sys,json;print(json.dumps({"origin":list(cognitive_memory.__path__)[0],"core":pydantic_core.__file__,"version":sys.version}))'],'py311-origin')
 assert str(target).lower() in json.loads(origin)['origin'].lower()
 # Same installed-wheel suite, repeated on the production interpreter ABI.
 tests=NODE/'mnemosyne-foundation-release-2vk63i6r/tests'
 files=['test_foundation_t6','test_activation_reclassification_guard','test_consolidation_round','test_consolidation_discard',
 'test_theory_loops','test_kitchen_matrix','test_scene_ranking','test_retrieve_contract_http','test_restore_existing_wal',
 'test_startup_read_only','test_phase4_migration','test_migration_engine']
 run([S['new_python'],'-S','-m','pytest',*[tests/('unit/'+x+'.py') for x in files],'-q','-p','no:cacheprovider','-o','pythonpath=',
  '--junitxml='+str(STATE/'py311-wheel-tests.xml')],'py311-wheel-tests',env={**ENV,'PYTHONPATH':str(target)+os.pathsep+str(tests.parent)})
 S['runtime_retarget']='accepted pure-Python wheel and exact locked versions installed for CPython 3.11; existing trusted interpreter -S, no old site-packages';save()
 print(json.dumps({'phase':S['phase'],'retarget':S['runtime_retarget'],'origin':json.loads(origin)},ensure_ascii=False))

elif MODE=='prepare':
 manifest=json.loads((REL/'release-manifest.json').read_text(encoding='utf-8'))
 release=STATE/'accepted-release';release.mkdir(exist_ok=True)
 for name,digest in manifest['artifacts'].items():
  source=REL/'artifacts'/name;assert sha(source)==digest;shutil.copy2(source,release/name);assert sha(release/name)==digest
 tgz=next(release.glob('*.tgz'))
 with tarfile.open(tgz) as z:
  for m in z.getmembers():assert (release/m.name).resolve().is_relative_to(release.resolve()) and not m.issym() and not m.islnk()
  z.extractall(release)
 py=release/'venv/Scripts/python.exe'
 run([sys.executable,'-m','venv',release/'venv'],'create-venv')
 lock=release/'requirements.lock';lock.write_text('\n'.join(x for x in (REL/'runtime-requirements.lock').read_text().splitlines() if x and not x.lower().startswith('mnemosyne '))+'\n',encoding='utf-8')
 run([py,'-m','pip','install','--no-index','--find-links',REL/'wheelhouse','-r',lock,next(release.glob('*.whl'))],'install-accepted')
 run([py,'-m','pip','check'],'pip-check')
 origin=run([py,'-c','import cognitive_memory,json;print(json.dumps({"origin":list(cognitive_memory.__path__)[0]}))'],'installed-origin')
 assert str(release/'venv').lower() in json.loads(origin)['origin'].lower()
 cfg=json.loads((HOST/'config.json').read_text(encoding='utf-8-sig'));old=cfg['cognitive_memory'];S['old_python']=old['python'];S['old_service']=str((HOST/old['service_root']).resolve())
 snapshots=STATE/'configuration-before';snapshots.mkdir(exist_ok=True)
 shutil.copy2(HOST/'config.json',snapshots/'pet-config.json')
 prof=Path.home()/'.dsh/profiles/desktop';S['dsh_profile']=str(prof)
 for n in ['package.json','pnpm-lock.yaml','cordis.patch.yml']:
  if (prof/n).exists():shutil.copy2(prof/n,snapshots/('dsh-'+n))
 link=prof/'node_modules/dsh-mnemosyne';S['old_plugin_target']=str(link.resolve())
 shutil.copytree(Path(S['old_service'])/'src',STATE/'rollback-service/src',ignore=shutil.ignore_patterns('__pycache__','*.pyc'),dirs_exist_ok=True)
 S['old_meta']=json.loads((BANK/'runtime/service.json').read_text())
 S['new_python']=str(py);S['new_service']=str(release/'package/service');S['new_plugin']=str(release/'package')
 S['backup_integrity']=inspect_db(Path(S['backup'])/'memory.db')
 S['artifact_hashes']=manifest['artifacts'];S['phase']='prepared';save()
 # The rollback script is reviewable before any production stop or pointer mutation.
 (STATE/'回滚方案.md').write_text('''# 生产回滚方案

执行：在本目录运行 `python rollback.py`。它先核对当前 Bank 服务元数据，停止对应 Node，保存切换后的 SQLite 一致性快照，再恢复停服窗口最终备份；恢复桌宠配置、DSH package/lock/patch 及原插件链接，使用冻结旧源码和原解释器启动同一端口。恢复前后均保留数据，不硬删 Bank。完整数据回滚会撤销切换后新写入，应先保留 after-cutover 快照并安排重放；单纯程序故障优先只回退代码（rollback.py --code-only），保留现有数据。

仅当旧解释器及冻结源码仍可用、完整性核验通过时执行。恢复后核验 health、端口和检索。脚本拒绝停止元数据以外的进程。\n''',encoding='utf-8')
 shutil.copy2(Path(__file__),STATE/'deployment_operations.py')
 print(json.dumps({'phase':S['phase'],'state':str(STATE),'backup_integrity':S['backup_integrity'],'origin':json.loads(origin)},ensure_ascii=False))

elif MODE=='rehearse':
 if S['phase']=='rolled_back':
  S.setdefault('initial_meta',S['old_meta'])
  S['old_meta']=json.loads((BANK/'runtime/service.json').read_text())
 clone=STATE/'production-backup-rehearsal';clone.mkdir(exist_ok=True)
 run([S['new_python'],'-m','cognitive_memory.cli','--data-dir',clone,'restore',S['backup']],'clone-restore')
 p,m,base=start(clone,0,S['new_python'],name='clone-new',no_worker=True)
 try:
  h=api(base,'/api/v1/health');S['clone_new_health']={k:h.get(k) for k in ['ok','overall','version']}
 finally:stop_current(clone,m)
 after=inspect_db(clone/'data/memory.db');assert after['schema']==S['backup_integrity']['schema'],'unreviewed schema migration'
 assert after['counts']==S['backup_integrity']['counts'],'unexpected cognitive object count change'
 p,m,base=start(clone,0,S['old_python'],STATE/'rollback-service',name='clone-rollback',no_worker=True)
 try:
  h=api(base,'/api/v1/health');S['clone_old_health']={k:h.get(k) for k in ['ok','overall','version']}
 finally:stop_current(clone,m)
 run([S['new_python'],'-m','cognitive_memory.cli','--data-dir',clone,'restore',S['backup']],'clone-rollback-restore')
 assert inspect_db(clone/'data/memory.db')==S['backup_integrity']
 S['phase']='rehearsed';S['rollback_drill']='old frozen source started; backup restored; integrity/schema/counts equal';save()
 shutil.copy2(Path(__file__),STATE/'deployment_operations.py')
 print(json.dumps({'phase':S['phase'],'new':S['clone_new_health'],'old':S['clone_old_health'],'rollback':S['rollback_drill']},ensure_ascii=False))

elif MODE=='cutover':
 assert S['phase'] in ['rehearsed','rolled_back']
 if S.get('patched_artifact_dir'):
  import xml.etree.ElementTree as ET
  suite=ET.parse(STATE/'patched-production-runtime-tests.xml').getroot().find('testsuite')
  assert int(suite.get('tests'))>=670 and int(suite.get('failures'))==int(suite.get('errors'))==0
  patch=Path(S['patched_artifact_dir'])
  assert all(sha(patch/name)==digest for name,digest in S['artifact_hashes'].items())
  with tarfile.open(next(patch.glob('*.tgz'))) as z:
   content=z.extractfile('package/service/src/cognitive_memory/bootstrap.py').read()
  assert content==(Path(S['runtime_site'])/'cognitive_memory/bootstrap.py').read_bytes()
  (Path(S['new_service'])/'src/cognitive_memory/bootstrap.py').write_bytes(content)
  S['production_runtime_suite']={'tests':int(suite.get('tests')),'failures':0,'errors':0};save()
 shutil.copy2(Path(__file__),STATE/'deployment_operations.py')
 shutil.copy2(HERE/'production_rollback.py',STATE/'rollback.py')
 run([sys.executable,'-m','py_compile',STATE/'rollback.py',STATE/'deployment_operations.py'],'rollback-compile')
 current=json.loads((BANK/'runtime/service.json').read_text())
 assert current['port']==S['old_meta']['port']
 if S['phase']=='rehearsed':assert current['instance_id']==S['old_meta']['instance_id']
 base='http://127.0.0.1:'+str(current['port'])
 baseline=api(base,'/api/v1/retrieve',{'query':'Mnemosyne','force':True,'limit':3})
 S['baseline']={'status':baseline['status'],'count':baseline.get('count'),
  'ids':[x['id'] for x in baseline.get('items',[])], 'brief_hash':hashlib.sha256(baseline.get('brief','').encode()).hexdigest()}
 assert S['baseline']['count']>0,'choose a real existing query before cutover'
 shutil.copy2(BANK/'runtime/token',STATE/'configuration-before/runtime-token')
 # Pin only this package. An unrelated broken local dependency in this profile
 # prevents full-tree pnpm resolution; preserve all other dependencies verbatim.
 prof=Path(S['dsh_profile']);link=prof/'node_modules/dsh-mnemosyne'
 assert link.resolve() in [Path(S['old_plugin_target']).resolve(),Path(S['new_plugin']).resolve()]
 pkg=prof/'package.json';package=json.loads(pkg.read_text(encoding='utf-8'))
 package['dependencies']['dsh-mnemosyne']='link:'+S['new_plugin'].replace('\\','/')
 lockpath=prof/'pnpm-lock.yaml';locktext=lockpath.read_text(encoding='utf-8')
 pattern=r'(      dsh-mnemosyne:\n)        specifier: [^\n]+\n        version: [^\n]+'
 replacement='\\1        specifier: '+package['dependencies']['dsh-mnemosyne']+'\n        version: '+package['dependencies']['dsh-mnemosyne']
 locknew,n=re.subn(pattern,lambda m:m.group(1)+'        specifier: '+package['dependencies']['dsh-mnemosyne']+'\n        version: '+package['dependencies']['dsh-mnemosyne'],locktext)
 assert n==1,'unexpected DSH lock structure; no changes made'
 if link.resolve()!=Path(S['new_plugin']).resolve():
  assert link.lstat().st_file_attributes & 1024
  os.rmdir(link) # remove this verified junction, never its target tree
  run(['cmd','/c','mklink','/J',link,S['new_plugin']],'pin-dsh-junction')
 pkg.write_text(json.dumps(package,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');lockpath.write_text(locknew,encoding='utf-8')
 assert link.resolve()==Path(S['new_plugin']).resolve()
 # Freeze host auto-start for the maintenance window and pin the accepted service.
 cfg=json.loads((HOST/'config.json').read_text(encoding='utf-8-sig'))
 block=cfg['cognitive_memory'];block.update(service_root=S['new_service'],python=S['new_python'],
  data_dir=str(BANK),base_url=base,auto_start=False)
 (HOST/'config.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 S['phase']='maintenance';save()
 try:
  stop_current(BANK,current)
  # Final offline snapshot is the rollback source, not the earlier live rehearsal snapshot.
  raw=run([S['new_python'],'-m','cognitive_memory.cli','--data-dir',BANK,'backup','-o',STATE/'final-backups'],'final-backup')
  backup=json.loads(raw);S['final_backup']=backup['package'];S['final_backup_integrity']=inspect_db(Path(backup['backup_db']));save()
  assert (prof/'node_modules/dsh-mnemosyne').resolve()==Path(S['new_plugin']).resolve()
  # External mode prevents a second Node owner from racing the shared Bank.
  patch=prof/'cordis.patch.yml';text=patch.read_text(encoding='utf-8')
  text+='\n# Mnemosyne accepted production deployment; shared Node, single Bank.\n- id: dsh-mnemosyne\n  name: dsh-mnemosyne\n  config:\n    auto_start: false\n    base_url: '+json.dumps(base)+'\n    token: '+json.dumps((BANK/'runtime/token').read_text().strip())+'\n'
  patch.write_text(text,encoding='utf-8')
  p,m,base=start(BANK,current['port'],S['new_python'],name='production-new')
  S['production_meta']=m;S['production_launcher_pid']=p.pid;S['phase']='switched';save()
  for _ in range(150):
   h=api(base,'/api/v1/health')
   if h.get('ok'):break
   time.sleep(.2)
  assert h.get('ok'), 'new production health not ready'
  found=api(base,'/api/v1/retrieve',{'query':'Mnemosyne','force':True,'limit':3})
  assert found['context_usable'] and found['count']>0
  assert set(S['baseline']['ids']) & {x['id'] for x in found['items']},'baseline memory continuity failed'
  blocked=api(base,'/api/v1/retrieve',{'query':'Mnemosyne','force':True,'limit':3,'token_budget':0})
  assert blocked['status']=='CONTEXT_UNAVAILABLE' and blocked['context_usable'] is False and blocked['retrieval_ready'] is False
  assert blocked['count']==blocked['token_estimate']==0 and blocked['brief']==''
  S['production_health']={k:h.get(k) for k in ['ok','overall','version','outbox_pending']}
  S['production_smoke']={'existing_memory_continuity':True,'budget_contract':True,'count':found['count']}
  S['phase']='smoke_passed';save()
  print(json.dumps({'phase':S['phase'],'health':S['production_health'],'smoke':S['production_smoke']},ensure_ascii=False))
 except Exception:
  save()
  # Always recover the prior deployment after a failed switch; never leave it stopped.
  if 'final_backup' in S:
   run([sys.executable,STATE/'rollback.py','--code-only'],'automatic-code-rollback')
  else:
   shutil.copy2(STATE/'configuration-before/pet-config.json',HOST/'config.json')
   start(BANK,current['port'],S['old_python'],STATE/'rollback-service',name='early-rollback')
  raise
