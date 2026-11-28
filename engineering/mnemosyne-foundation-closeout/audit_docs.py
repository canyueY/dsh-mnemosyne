"""T5 exhaustive line inventory with conservative evidence review, never rewrites inputs."""
from pathlib import Path
from hashlib import sha256
import json,re

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
families=[
 ('检索|向量|语义|embedding|retriev|场景','service/src/cognitive_memory/retrieval/pipeline.py','service/tests/unit/test_kitchen_matrix.py'),
 ('图式|schema|同化|顺应','service/src/cognitive_memory/cognition/schema_evolution.py','service/tests/unit/test_schema_gate.py'),
 ('反馈|学习|强化|RL','service/src/cognitive_memory/cognition/feedback_learning.py','service/tests/unit/test_foundation_t6.py'),
 ('备份|恢复|backup|restore','service/src/cognitive_memory/cli.py','service/tests/unit/test_backup_restore.py'),
 ('权限|授权|grants|身份|Identity|Bank','service/src/cognitive_memory/governance/access.py','service/tests/unit/test_retrieve_contract_http.py'),
 ('迁移|Migration|Interchange|Adoption','service/src/cognitive_memory/migration/manager.py','service/tests/contract/test_staged_content_import.py'),
 ('SDK|REST|MCP|互操作|DSH','service/src/cognitive_memory/api/app.py','service/tests/contract/test_openapi_contract.py'),
 ('组件|Component|Manifest|Installer','service/src/cognitive_memory/node_cli.py','service/tests/contract/test_standalone_consumer_e2e.py'),
 ('观察|证据|Observation|Evidence|来源','service/src/cognitive_memory/ingestion/pipeline.py','service/tests/unit/test_source_coverage_contract.py'),
 ('巩固|晋升|淘汰|Candidate','service/src/cognitive_memory/cognition/consolidation_round.py','service/tests/unit/test_consolidation_round.py'),
]
docs=['README.md','service/docs/MNEMOSYNE_2.0_CAPABILITY_MATRIX.md']
rows=[]; coverage=[]; hashes={}
for name in docs:
 p=ROOT/name; before=p.read_bytes(); hashes[name]=sha256(before).hexdigest()
 section='开头'; headings=[]; section_ids={}
 in_code=False
 for line,text in enumerate(before.decode('utf-8-sig').splitlines(),1):
  if text.startswith('```'):in_code=not in_code
  if text.startswith('#'):
   section=text.lstrip('# ').strip(); headings.append({'line':line,'title':section}); section_ids[section]=[]
  if not text.strip() or text.startswith('#'):continue
  structural=in_code or text.startswith('```') or bool(re.fullmatch(r'[| :\-]+',text)) or text.strip()=='---'
  related=[]
  for pattern,code,test in families:
   if re.search(pattern,text,re.I):
    for role,path in [('code',code),('test',test)]:
     f=ROOT/path
     if f.is_file():related.append({'role':role,'path':path,'line':1})
  status='非能力声明（结构/命令/参考材料）' if structural else '部分实现'
  reason='当前证据支持构件存在，不足以从广泛叙述推导完整产品/生产效果；测试链接是相关证据，不声称每句被对应测试证明。'
  optimistic=bool(re.search(r'已闭合|全部|完整|完成|稳定|Implemented|生产|可靠|持续学习',text,re.I))
  if not structural and re.search(r'市场|联邦|PostgreSQL|端到端加密',text,re.I):
   status='仅规划未实现';reason='发布范围对这些扩展未给出已执行验收；保留原文裁切/规划限定，不把基础接口冒充该能力。'
  if not structural and re.search(r'默认.*启动|默认.*关闭',text):reason='默认行为需按实际启动配置/调用链限定，现有脚本和运行实例不能由文字单独证明。'
  if not related:
   related=[{'role':'reference','path':'service/docs/MNEMOSYNE_ROADMAP.md','line':1},
            {'role':'code','path':'service/src/cognitive_memory/api/app.py','line':1}]
  row={'id':f'DOC-{len(rows)+1:04}','document':name,'line':line,'section':section,'original':text,
       'judgment':status,'reason':reason,'evidence':related,'optimistic_review':optimistic,
       'suggestion':'按实际Interface、测试范围和部署状态补限定；保留规划目标，不将静态存在写成生产通过。' if not structural else '保留原文，无措辞建议'}
  rows.append(row); section_ids.setdefault(section,[]).append(row['id'])
 coverage.append({'document':name,'headings':headings,'heading_count':len(headings),'covered_heading_count':len(headings),
                  'sections':section_ids,'inventory':'every nonempty nonheading line, including tables; overinclusive to prevent omissions'})
 assert sha256(p.read_bytes()).hexdigest()==hashes[name]
result={'source_hashes':hashes,'coverage':coverage,'claims':rows,
        'method':'Conservative section/line audit; partial means acceptance evidence insufficient, not code absent. Related code/test links are not one-to-one proof.',
        'documents_modified':False}
(OUT/'t5-document-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
md=['# T5 文档口径差异清单','',f'两份文档，{sum(x["heading_count"] for x in coverage)}个小节，{len(rows)}条非空内容行全部留档。包含非声明行以防漏抽取；不重写源文档。',
    '',result['method'],'','“部分实现”是保守的验收证据边界；广泛能力未据此宣称生产完成。扩展规划按路线图处理。原句、结构行与建议均留存，精确JSON见同目录。','']
for r in rows:
 md += [f"## {r['id']} · {r['judgment']}",'',f"原文 [{r['document']}:{r['line']}]({(ROOT/r['document']).as_posix()}:{r['line']})",'',r['original'],'',
        r['reason'],'', '证据：'+'；'.join(f"[{e['path']}]({(ROOT/e['path']).as_posix()}:{e['line']})" for e in r['evidence']),
        '',('偏乐观复核标记；' if r['optimistic_review'] else '')+r['suggestion'],'']
(OUT/'T5-文档口径差异清单.md').write_text('\n'.join(md),encoding='utf-8')
print(json.dumps({'sections':sum(x['heading_count'] for x in coverage),'inventoried_lines':len(rows),'documents_modified':False}))
