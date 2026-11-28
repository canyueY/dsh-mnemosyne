# unit.test_retrieval_planner

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_retrieval_planner.py`](../../../../service/tests/unit/test_retrieval_planner.py) · 78 行 · hash `5575acaf7e6d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_retrieval_planner.md` |
| 源码路径 | `service/tests/unit/test_retrieval_planner.py` |
| 模块 | `unit.test_retrieval_planner` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 78 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_FIXTURES` | constant | 21 | `_FIXTURES = Path(__file__).resolve().parents[1] / 'retrieval' / 'fixtures' / 'trigger_cases.json'`  |
| `RetrievalPlannerTests` | class | 26 | `class RetrievalPlannerTests`  |
| `RetrievalPlannerTests.test_fixture_triggers` | method | 27 | `def test_fixture_triggers(self) -> None`  |
| `RetrievalPlannerTests.test_force_overrides_chitchat` | method | 37 | `def test_force_overrides_chitchat(self) -> None`  |
| `RetrievePipelineTests` | class | 43 | `class RetrievePipelineTests`  |
| `RetrievePipelineTests.setUp` | method | 44 | `def setUp(self) -> None`  |
| `RetrievePipelineTests.tearDown` | method | 49 | `def tearDown(self) -> None`  |
| `RetrievePipelineTests.test_not_needed` | method | 53 | `def test_not_needed(self) -> None`  |
| `RetrievePipelineTests.test_found_and_no_match` | method | 58 | `def test_found_and_no_match(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.retrieval.pipeline`
- `cognitive_memory.retrieval.pipeline.RESULT_FOUND`
- `cognitive_memory.retrieval.pipeline.RESULT_NOT_NEEDED`
- `cognitive_memory.retrieval.pipeline.RESULT_NO_MATCH`
- `cognitive_memory.retrieval.pipeline.run_retrieve`
- `cognitive_memory.retrieval.planner`
- `cognitive_memory.retrieval.planner.plan_retrieval`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `json`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.retrieval.pipeline](../../service/cognitive_memory/retrieval/pipeline.md)
- [cognitive_memory.retrieval.planner](../../service/cognitive_memory/retrieval/planner.md)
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

直接打开 [`service/tests/unit/test_retrieval_planner.py`](../../../../service/tests/unit/test_retrieval_planner.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
