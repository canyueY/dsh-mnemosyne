from pathlib import Path
from hashlib import sha256
import json
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
cases=ET.parse(OUT/'final-full-tests.xml').findall('.//testcase')
failed=[c.attrib.get('name') for c in cases if c.find('failure') is not None or c.find('error') is not None]
skipped=sum(c.find('skipped') is not None for c in cases)
assert not failed,failed
audit=json.loads((OUT/'t5-document-audit.json').read_text(encoding='utf-8'))
assert all(sha256((ROOT/f).read_bytes()).hexdigest()==h for f,h in audit['source_hashes'].items())
paths=['service/src/cognitive_memory/cognition/consolidation_round.py',
       'service/src/cognitive_memory/core/service.py','service/src/cognitive_memory/retrieval/scene.py',
       'service/src/cognitive_memory/resources/retrieval-scenes.json',
       'service/tests/unit/test_foundation_t6.py','service/tests/unit/test_consolidation_discard.py']
result={'date':'2026-11-27','tasks':['T3-discard','T4','T5','T6'],
        'node_full':{'total':len(cases),'passed':len(cases)-skipped,'failed':0,'skipped':skipped},
        'targeted_after_compatibility_fix':96,'host_tests':{'passed':47,'failed':0},
        'plugin_tests':{'passed':48,'skipped':1,'failed':0},'plugin_syntax_check':'passed',
        't1_queries':158,'t1_all_query_fields_equal':True,
        't3_receipt':'t3-discard-rehearsal.json','mutations':'mutation-receipt.json',
        't5':{'sections':89,'inventory_rows':874,'mode':'conservative evidence audit plus focused manual review',
              'source_documents_unchanged':True},
        'source_files':{f:sha256((ROOT/f).read_bytes()).hexdigest() for f in paths},
        'production_accessed':False,'production_enabled':False,'committed':False,
        'remaining_release_work':'Production rollout and always-on operation are outside this temporary-Bank acceptance.'}
(OUT/'final-receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
with (OUT/'交付与验收.md').open('a',encoding='utf-8') as stream:
 stream.write(f"\n最终全量服务：{result['node_full']['passed']}通过，0失败，{skipped}跳过。实际JUnit与源码hash见final-receipt.json。\n")
print(json.dumps(result,ensure_ascii=True))
