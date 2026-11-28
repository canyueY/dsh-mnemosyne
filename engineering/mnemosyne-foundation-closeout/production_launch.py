"""Hidden Windows logon entry: start the pinned accepted Node, using existing Bank credentials."""
from pathlib import Path
import json,sys,urllib.error
sys.path.insert(0,str(Path(__file__).resolve().parent))
import deployment_operations as d

if __name__=='__main__':
 if d.S['phase'] not in ['smoke_passed','production_passed']:
  raise SystemExit('Deployment is in maintenance or rolled back; automatic start suppressed.')
 base='http://127.0.0.1:'+str(d.S['old_meta']['port'])
 try:
  h=d.api(base,'/api/v1/health')
 except (OSError,urllib.error.URLError):h=None
 if h is None:
  p,m,base=d.start(d.BANK,d.S['old_meta']['port'],d.S['new_python'],name='production-startup')
  d.S['production_meta']=m;d.S['production_launcher_pid']=p.pid;d.save()
  print(json.dumps({'started':True,'pid':m['pid'],'port':m['port']}))
 else:
  print(json.dumps({'started':False,'existing_service':True,'health':h.get('overall')}))
