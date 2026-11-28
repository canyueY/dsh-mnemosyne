"""Deliberately break guards ONLY in temporary source copies, require pytest red."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,os,shutil,subprocess,sys

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
results=[]
for name,file,old,new,selection in [
 ('feedback_freeze','cognition/feedback_learning.py','"confidence_delta": 0.0','"confidence_delta": 0.1','feedback_confidence_freeze'),
 ('activation_guard','ingestion/pipeline.py','return "candidate", meta','return "active", meta','no_evidence_activation_guard')]:
 with TemporaryDirectory(prefix='mnemosyne-mutant-') as tmp:
  src=Path(tmp)/'src';shutil.copytree(ROOT/'service/src/cognitive_memory',src/'cognitive_memory',ignore=shutil.ignore_patterns('__pycache__'))
  path=src/'cognitive_memory'/file
  text=path.read_text(encoding='utf-8');assert old in text
  path.write_text(text.replace(old,new),encoding='utf-8')
  env=os.environ.copy();env['PYTHONPATH']=str(src)
  run=subprocess.run([sys.executable,'-m','pytest',str(ROOT/'service/tests/unit/test_foundation_t6.py'),
     '-o',f'pythonpath={src}','-k',selection,'-q','-p','no:cacheprovider'],cwd=tmp,env=env,capture_output=True)
  log=run.stdout.decode('utf-8',errors='replace')+run.stderr.decode('utf-8',errors='replace')
  (OUT/f'mutation-{name}.txt').write_text(log,encoding='utf-8')
  assert run.returncode==1 and 'AssertionError' in log,log
  results.append({'guard':name,'exit_code':run.returncode,'expected_red':True,'scope':'temporary copy only'})
(OUT/'mutation-receipt.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8')
print(json.dumps(results))
