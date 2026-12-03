# unit.test_spatiotemporal_p1

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_spatiotemporal_p1.py`](../../../../service/tests/unit/test_spatiotemporal_p1.py) · 129 行 · hash `edabfb552c74`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_spatiotemporal_p1.md` |
| 源码路径 | `service/tests/unit/test_spatiotemporal_p1.py` |
| 模块 | `unit.test_spatiotemporal_p1` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 129 |

## 2. 职责

P1 时空元数据：T-01 发生时间≠记录时间；ST-04 历史位置≠当前位置。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SpatiotemporalP1Tests` | class | 29 | `class SpatiotemporalP1Tests`  |
| `SpatiotemporalP1Tests.setUp` | method | 30 | `def setUp(self) -> None`  |
| `SpatiotemporalP1Tests.tearDown` | method | 35 | `def tearDown(self) -> None`  |
| `SpatiotemporalP1Tests.test_t01_occurred_at_independent_of_recorded_at` | method | 39 | `def test_t01_occurred_at_independent_of_recorded_at(self) -> None` T-01：发生时间与记录时间独立保存。 |
| `SpatiotemporalP1Tests.test_st04_historical_space_not_treated_as_current` | method | 57 | `def test_st04_historical_space_not_treated_as_current(self) -> None` ST-04：历史位置在 mode=current 下降权，不挤掉当前空间。 |
| `SpatiotemporalP1Tests.test_attach_does_not_invent_space` | method | 121 | `def test_attach_does_not_invent_space(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.attach_spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.is_historical_space`
- `cognitive_memory.domain.spatiotemporal.spatiotemporal_score`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.domain.spatiotemporal](../../service/cognitive_memory/domain/spatiotemporal.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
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

直接打开 [`service/tests/unit/test_spatiotemporal_p1.py`](../../../../service/tests/unit/test_spatiotemporal_p1.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
