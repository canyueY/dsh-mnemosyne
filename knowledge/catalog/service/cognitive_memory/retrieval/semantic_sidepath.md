# cognitive_memory.retrieval.semantic_sidepath

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/semantic_sidepath.py`](../../../../../service/src/cognitive_memory/retrieval/semantic_sidepath.py) · 121 行 · hash `9c7a59527414`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/semantic_sidepath.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/semantic_sidepath.py` |
| 模块 | `cognitive_memory.retrieval.semantic_sidepath` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 121 |

## 2. 职责

P3 semantic side-path — assistive recall only.

Hard rules:
- Never authorizes Verified / lifecycle changes.
- Never replaces Evidence or FTS as sole truth.
- Output is tagged assistive_only / authoritative=false.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `assist_rerank` | function | 17 | `def assist_rerank(query: str, items: list[dict[str, Any]], *, weight: float=0.25, scorer: SemanticScorer \| None=None, content_key: str='content') -> dict[str, Any]` Blend semantic score into existing lexical totals. Does not drop FTS hits. |
| `pool_suggest` | function | 56 | `def pool_suggest(query: str, corpus: list[dict[str, Any]], *, limit: int=5, min_score: float=0.35, scorer: SemanticScorer \| None=None, content_key: str='content', id_key: str='id') -> dict[str, Any]` Scan a candidate pool by semantic similarity (side suggestions only). |
| `evaluate_assist` | function | 96 | `def evaluate_assist(query: str, *, fts_ids: list[str], relevant_ids: list[str], pool: list[dict[str, Any]], limit: int=5, min_score: float=0.2) -> dict[str, Any]` Offline eval: does assist recover relevant ids FTS missed? Never writes. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.retrieval.semantic`
- `cognitive_memory.retrieval.semantic.SemanticScorer`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.retrieval.semantic](semantic.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.retrieval.live_eval](live_eval.md)
- [cognitive_memory.retrieval.pipeline](pipeline.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/semantic_sidepath.py`](../../../../../service/src/cognitive_memory/retrieval/semantic_sidepath.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
