# legacy.dsh-plugin.service.tests.unit.test_memory_service

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/tests/unit/test_memory_service.py`](../../../../../../../../legacy/dsh-plugin/service/tests/unit/test_memory_service.py) · 168 行 · hash `2eabbbe5727b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/tests/unit/test_memory_service.md` |
| 源码路径 | `legacy/dsh-plugin/service/tests/unit/test_memory_service.py` |
| 模块 | `legacy.dsh-plugin.service.tests.unit.test_memory_service` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 168 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MemoryServiceTests` | class | 26 | `class MemoryServiceTests`  |
| `MemoryServiceTests.setUp` | method | 27 | `def setUp(self) -> None`  |
| `MemoryServiceTests.tearDown` | method | 36 | `def tearDown(self) -> None`  |
| `MemoryServiceTests.test_observation_idempotent_and_working_memory` | method | 41 | `def test_observation_idempotent_and_working_memory(self) -> None`  |
| `MemoryServiceTests.test_version_conflict_and_search` | method | 60 | `def test_version_conflict_and_search(self) -> None`  |
| `MemoryServiceTests.test_context_natural_language_query_matches_observation` | method | 81 | `def test_context_natural_language_query_matches_observation(self) -> None`  |
| `MemoryServiceTests.test_fts_system_error_degrades_to_like` | method | 94 | `def test_fts_system_error_degrades_to_like(self) -> None`  |
| `MemoryServiceTests.test_context_and_feedback_invalidate` | method | 125 | `def test_context_and_feedback_invalidate(self) -> None`  |
| `MemoryServiceTests.test_outbox_recoverable` | method | 148 | `def test_outbox_recoverable(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `mnemosyne.core.service`
- `mnemosyne.core.service.ConflictError`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.ContextBuildIn`
- `mnemosyne.domain.models.FeedbackIn`
- `mnemosyne.domain.models.MemoryProposeIn`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryType`
- `mnemosyne.domain.models.MemoryUpdateIn`
- `mnemosyne.domain.models.ObservationIn`
- `mnemosyne.domain.models.SearchQuery`
- `mnemosyne.domain.models.SourceKind`
- `mnemosyne.events.bus`
- `mnemosyne.events.bus.EventBus`
- `mnemosyne.jobs.dispatcher`
- `mnemosyne.jobs.dispatcher.BackgroundRuntime`
- `mnemosyne.storage.db`
- `mnemosyne.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `time`
- `unittest`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/tests/unit/test_memory_service.py`](../../../../../../../../legacy/dsh-plugin/service/tests/unit/test_memory_service.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
