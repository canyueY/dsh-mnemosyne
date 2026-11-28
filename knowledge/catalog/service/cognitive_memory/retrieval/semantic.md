# cognitive_memory.retrieval.semantic

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/semantic.py`](../../../../../service/src/cognitive_memory/retrieval/semantic.py) · 80 行 · hash `a68bc7334d1d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/semantic.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/semantic.py` |
| 模块 | `cognitive_memory.retrieval.semantic` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 80 |

## 2. 职责

可选语义空间：字符 n-gram 哈希向量 + 余弦相似度。

这是 P2 的最小实现，不替换现有 FTS/planner：
- 默认零依赖，离线可用；
- 可注入 `EmbeddingProvider` 换成模型向量；
- 输出只作为 recall 的一个加分信号，时间/情境/证据仍由现有链路负责。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TOKEN_RE` | constant | 17 | `_TOKEN_RE = re.compile('[a-zA-Z0-9_]+\|[\\u4e00-\\u9fff]')`  |
| `EmbeddingProvider` | class | 20 | `class EmbeddingProvider`  |
| `EmbeddingProvider.embed` | method | 21 | `def embed(self, text: str) -> Sequence[float]`  |
| `_tokens` | function | 24 | `def _tokens(text: str) -> list[str]`  |
| `hashed_embedding` | function | 35 | `def hashed_embedding(text: str, *, dims: int=512) -> list[float]` 确定性哈希向量；无需模型，适合测试/离线回退。 |
| `cosine` | function | 49 | `def cosine(a: Sequence[float], b: Sequence[float]) -> float`  |
| `SemanticScorer` | class | 61 | `class SemanticScorer` 把语义相似度转为 0..1 的排序加分。 |
| `SemanticScorer.__init__` | method | 64 | `def __init__(self, provider: EmbeddingProvider \| None=None) -> None`  |
| `SemanticScorer.embed` | method | 67 | `def embed(self, text: str) -> list[float]`  |
| `SemanticScorer.score` | method | 72 | `def score(self, query: str, text: str) -> float`  |
| `SemanticScorer.blend` | method | 76 | `def blend(lexical: float, semantic: float, *, weight: float=0.25) -> float` 语义只做加分，不压过证据/时间主排序。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `collections`
- `collections.Counter`
- `hashlib`
- `math`
- `re`
- `typing`
- `typing.Protocol`
- `typing.Sequence`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.retrieval.fusion](fusion.md)
- [cognitive_memory.retrieval.semantic_sidepath](semantic_sidepath.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/cognitive/fixtures/golden_samples.json](../../../tests/cognitive/fixtures/golden_samples.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/semantic.py`](../../../../../service/src/cognitive_memory/retrieval/semantic.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
