# unit.test_p3_semantic_sidepath

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p3_semantic_sidepath.py`](../../../../service/tests/unit/test_p3_semantic_sidepath.py) · 102 行 · hash `f18993f3c0e7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p3_semantic_sidepath.md` |
| 源码路径 | `service/tests/unit/test_p3_semantic_sidepath.py` |
| 模块 | `unit.test_p3_semantic_sidepath` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 102 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SemanticSidepathTests` | class | 21 | `class SemanticSidepathTests`  |
| `SemanticSidepathTests.setUp` | method | 22 | `def setUp(self) -> None`  |
| `SemanticSidepathTests.tearDown` | method | 28 | `def tearDown(self) -> None`  |
| `SemanticSidepathTests.test_assist_rerank_tags_non_authoritative` | method | 32 | `def test_assist_rerank_tags_non_authoritative(self) -> None`  |
| `SemanticSidepathTests.test_pool_suggest_never_verified` | method | 44 | `def test_pool_suggest_never_verified(self) -> None`  |
| `SemanticSidepathTests.test_evaluate_assist_novel_hits` | method | 54 | `def test_evaluate_assist_novel_hits(self) -> None`  |
| `SemanticSidepathTests.test_retrieve_pipeline_semantic_channel` | method | 68 | `def test_retrieve_pipeline_semantic_channel(self) -> None`  |
| `SemanticSidepathTests.test_claim_semantic_suggest_unverified` | method | 87 | `def test_claim_semantic_suggest_unverified(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.retrieval.pipeline`
- `cognitive_memory.retrieval.pipeline.run_retrieve`
- `cognitive_memory.retrieval.semantic_sidepath`
- `cognitive_memory.retrieval.semantic_sidepath.assist_rerank`
- `cognitive_memory.retrieval.semantic_sidepath.evaluate_assist`
- `cognitive_memory.retrieval.semantic_sidepath.pool_suggest`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.retrieval.pipeline](../../service/cognitive_memory/retrieval/pipeline.md)
- [cognitive_memory.retrieval.semantic_sidepath](../../service/cognitive_memory/retrieval/semantic_sidepath.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_p3_semantic_sidepath.py`](../../../../service/tests/unit/test_p3_semantic_sidepath.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
