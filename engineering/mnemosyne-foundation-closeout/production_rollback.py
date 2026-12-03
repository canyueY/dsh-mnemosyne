"""Rollback helper copied beside deployment-state.json before the cutover."""
from pathlib import Path
import json,shutil,subprocess,sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
import deployment_operations as d

if __name__=='__main__':
 assert (d.STATE/'deployment-state.json').is_file()
 if '--check' in sys.argv:
  assert Path(d.S['final_backup'],'memory.db').is_file()
  assert Path(d.S['old_python']).is_file()
  assert (d.STATE/'rollback-service/src/cognitive_memory/main.py').is_file()
  assert (d.STATE/'configuration-before/pet-config.json').is_file()
  health=d.api('http://127.0.0.1:'+str(d.S['old_meta']['port']),'/api/v1/health')
  assert health.get('ok')
  print(json.dumps({'rollback_preconditions':'passed','production_health':health.get('overall'),'writes':False}))
  raise SystemExit(0)
 meta=json.loads((d.BANK/'runtime/service.json').read_text())
 d.stop_current(d.BANK,meta)
 d.run([d.S['new_python'],'-m','cognitive_memory.cli','--data-dir',d.BANK,'backup','-o',d.STATE/'after-cutover-backup'],'rollback-safety-backup')
 if '--code-only' not in sys.argv:
  d.run([d.S['new_python'],'-m','cognitive_memory.cli','--data-dir',d.BANK,'restore',d.S['final_backup']],'rollback-data')
 snap=d.STATE/'configuration-before'
 if (snap/'runtime-token').exists():shutil.copy2(snap/'runtime-token',d.BANK/'runtime/token')
 shutil.copy2(snap/'pet-config.json',d.HOST/'config.json')
 prof=Path(d.S['dsh_profile'])
 for n in ['package.json','pnpm-lock.yaml','cordis.patch.yml']:
  if (snap/('dsh-'+n)).exists():shutil.copy2(snap/('dsh-'+n),prof/n)
 link=prof/'node_modules/dsh-mnemosyne'
 assert link.resolve() in [Path(d.S['new_plugin']).resolve(),Path(d.S['old_plugin_target']).resolve()]
 if link.resolve()!=Path(d.S['old_plugin_target']).resolve():
  assert link.lstat().st_file_attributes & 1024
  os.rmdir(link)
  subprocess.run(['cmd','/c','mklink','/J',str(link),d.S['old_plugin_target']],check=True,capture_output=True)
 p,m,base=d.start(d.BANK,d.S['old_meta']['port'],d.S['old_python'],d.STATE/'rollback-service',name='production-rollback')
 health=d.api(base,'/api/v1/health')
 d.S.update(phase='rolled_back',rollback_health={k:health.get(k) for k in ['ok','overall','version']});d.save()
 startup=d.S.get('startup_entry')
 if startup:
  entry=Path(startup)
  if (snap/'startup-before.vbs').exists():shutil.copy2(snap/'startup-before.vbs',entry)
  elif entry.is_file() and str(d.STATE) in entry.read_text(encoding='utf-16'):entry.unlink()
 print(json.dumps({'phase':'rolled_back','health':d.S['rollback_health'],'data_restored':'--code-only' not in sys.argv}))
