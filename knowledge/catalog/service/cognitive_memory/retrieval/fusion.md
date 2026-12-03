# cognitive_memory.retrieval.fusion

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/fusion.py`](../../../../../service/src/cognitive_memory/retrieval/fusion.py) · 335 行 · hash `f04ea9ca925f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/fusion.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/fusion.py` |
| 模块 | `cognitive_memory.retrieval.fusion` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 335 |

## 2. 职责

词法改进 + 多路召回融合（E09）。

- NFKC + 中文词法规范化
- 范围/时间前过滤；融合后强制复核（防越权 Bank / 不适用时间泄漏）
- 可选向量通道：去重 RRF；默认哈希向量标 hash，不冒充高质量 embedding
- 反证独立通道，预算截断时未检查 → partial/unknown
- 当前 vs 历史模式

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_CN_RE` | constant | 22 | `_CN_RE = re.compile('[\\u4e00-\\u9fff]+')`  |
| `_WORD_RE` | constant | 23 | `_WORD_RE = re.compile('[a-zA-Z0-9_]+\|[\\u4e00-\\u9fff]')`  |
| `nfkc_normalize` | function | 26 | `def nfkc_normalize(text: str) -> str`  |
| `lexical_tokens` | function | 30 | `def lexical_tokens(text: str) -> list[str]` 中文：单字 + bigram；英文：小写词。先 NFKC。 |
| `lexical_score` | function | 47 | `def lexical_score(query: str, content: str) -> float`  |
| `_parse_ts` | function | 58 | `def _parse_ts(value: str \| None) -> datetime \| None`  |
| `prefilter_candidates` | function | 67 | `def prefilter_candidates(items: Iterable[dict[str, Any]], *, allowed_banks: set[str] \| None, mode: str='current', at: str \| None=None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]` 召回前尽量过滤越权 Bank / 不适用时间。 |
| `postfilter_recheck` | function | 98 | `def postfilter_recheck(items: Iterable[dict[str, Any]], *, allowed_banks: set[str] \| None, mode: str='current', at: str \| None=None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]` 输出前必复核，防止融合路径泄漏。 |
| `rrf_fuse` | function | 109 | `def rrf_fuse(rankings: list[list[str]], *, k: int=60) -> dict[str, float]` 去重 Reciprocal Rank Fusion。 |
| `_hash_channel_label` | function | 126 | `def _hash_channel_label(provider: str \| None) -> dict[str, Any]`  |
| `fuse_channels` | function | 141 | `def fuse_channels(*, query: str, candidates: list[dict[str, Any]], allowed_banks: set[str] \| None=None, mode: str='current', at: str \| None=None, limit: int=8, use_vector: bool=True, embedding_provider: str \| None=None, counterevidence: list[dict[str, Any]] \| None=None, counterevidence_budget: int=3) -> dict[str, Any]` 多路融合主入口。 |
| `ablation_report` | function | 286 | `def ablation_report(*, query: str, candidates: list[dict[str, Any]], allowed_banks: set[str] \| None=None, mode: str='current', limit: int=5) -> dict[str, Any]` 可复现消融：基线（原文序）/ 词法 / 融合；离线本地，无付费模型。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.retrieval.semantic`
- `cognitive_memory.retrieval.semantic.cosine`
- `cognitive_memory.retrieval.semantic.hashed_embedding`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `math`
- `re`
- `typing`
- `typing.Any`
- `typing.Iterable`
- `unicodedata`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.retrieval.semantic](semantic.md)

## 5. 被谁使用

- [ablation_retrieval_fusion](../../../service-scripts/ablation_retrieval_fusion.md)
- [cognitive_memory.retrieval.pipeline](pipeline.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/fusion.py`](../../../../../service/src/cognitive_memory/retrieval/fusion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
