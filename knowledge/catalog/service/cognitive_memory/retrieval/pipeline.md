# cognitive_memory.retrieval.pipeline

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/pipeline.py`](../../../../../service/src/cognitive_memory/retrieval/pipeline.py) · 345 行 · hash `328fb1dcfb75`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/pipeline.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/pipeline.py` |
| 模块 | `cognitive_memory.retrieval.pipeline` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 345 |

## 2. 职责

分层检索管线：plan → recall → filter → score → optional deepen。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `RESULT_FOUND` | constant | 20 | `RESULT_FOUND = 'FOUND'`  |
| `RESULT_PARTIAL` | constant | 21 | `RESULT_PARTIAL = 'PARTIAL'`  |
| `RESULT_NO_MATCH` | constant | 22 | `RESULT_NO_MATCH = 'NO_MATCH'`  |
| `RESULT_FAILED` | constant | 23 | `RESULT_FAILED = 'FAILED'`  |
| `RESULT_NOT_NEEDED` | constant | 24 | `RESULT_NOT_NEEDED = 'NOT_NEEDED'`  |
| `_brief_from_fragments` | function | 27 | `def _brief_from_fragments(fragments: list[dict[str, Any]]) -> str` Render the same brief format as MemoryService.build_context. |
| `_filter_candidates` | function | 44 | `def _filter_candidates(memories: list[Memory], plan: QueryPlan) -> list[Memory]`  |
| `_rank` | function | 55 | `def _rank(memories: list[Memory], query: str, *, mode: str) -> list[tuple[Memory, dict[str, Any]]]`  |
| `run_retrieve` | function | 69 | `def run_retrieve(service: MemoryService, *, query: str, force: bool=False, limit: int=8, mode: str='current', spatiotemporal_rerank: bool=True, emotion_rerank: bool=False, semantic_assist: bool=True, semantic_weight: float=0.25, ab_experiment: bool=False, ab_subject_key: str='', token_budget: int \| None=None, types: list \| None=None, domain: str \| None=None) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.Memory`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.governance.ab_experiment`
- `cognitive_memory.governance.ab_experiment.resolve_semantic_assist_arm`
- `cognitive_memory.retrieval.fusion`
- `cognitive_memory.retrieval.fusion.fuse_channels`
- `cognitive_memory.retrieval.planner`
- `cognitive_memory.retrieval.planner.QueryPlan`
- `cognitive_memory.retrieval.planner.plan_retrieval`
- `cognitive_memory.retrieval.scoring`
- `cognitive_memory.retrieval.scoring.score_memory`
- `cognitive_memory.retrieval.semantic_sidepath`
- `cognitive_memory.retrieval.semantic_sidepath.assist_rerank`
- `time`
- `traceback`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.governance.ab_experiment](../governance/ab_experiment.md)
- [cognitive_memory.retrieval.fusion](fusion.md)
- [cognitive_memory.retrieval.planner](planner.md)
- [cognitive_memory.retrieval.scoring](scoring.md)
- [cognitive_memory.retrieval.semantic_sidepath](semantic_sidepath.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.retrieval](__init__.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/pipeline.py`](../../../../../service/src/cognitive_memory/retrieval/pipeline.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
