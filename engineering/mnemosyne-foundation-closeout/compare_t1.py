from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
base=json.loads((ROOT/'engineering/mnemosyne-retrieval-benchmark-v1/baseline.json').read_text(encoding='utf-8'))
current=json.loads((OUT/'t4-benchmark.json').read_text(encoding='utf-8'))
differences=[{'id':a['id'],'before':a,'after':b} for a,b in zip(base['queries'],current['queries']) if a!=b]
result={'baseline':'engineering/mnemosyne-retrieval-benchmark-v1/baseline.json',
        'candidate':'t4-benchmark.json','query_count':len(current['queries']),
        'all_queries_equal':not differences and len(base['queries'])==len(current['queries']),
        'metrics_equal':base['metrics']==current['metrics'],'differences':differences,
        'metrics':current['metrics'],'note':'Source fingerprint excluded, per-query status/order/score and all evaluation fields compared exactly.'}
(OUT/'t4-comparison.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='differences'}))
assert result['all_queries_equal'] and result['metrics_equal']
