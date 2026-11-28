# unit.test_worker_fencing

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_worker_fencing.py`](../../../../service/tests/unit/test_worker_fencing.py) · 93 行 · hash `5e301ab857c6`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_worker_fencing.md` |
| 源码路径 | `service/tests/unit/test_worker_fencing.py` |
| 模块 | `unit.test_worker_fencing` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 93 |

## 2. 职责

E11：worker fencing 单元覆盖（配合 AC40）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `WorkerFencingTests` | class | 18 | `class WorkerFencingTests`  |
| `WorkerFencingTests.setUp` | method | 19 | `def setUp(self) -> None`  |
| `WorkerFencingTests.tearDown` | method | 24 | `def tearDown(self) -> None`  |
| `WorkerFencingTests.test_stale_generation_rejected_at_write_layer` | method | 28 | `def test_stale_generation_rejected_at_write_layer(self) -> None`  |
| `WorkerFencingTests.test_stale_worker_cannot_write_memory_after_takeover` | method | 44 | `def test_stale_worker_cannot_write_memory_after_takeover(self) -> None` F11/C02: takeover inside the real consolidation write window. |
| `WorkerFencingTests.test_background_consolidation_gate` | method | 83 | `def test_background_consolidation_gate(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cognition`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.enable_background_consolidation`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.domain.models.TaskCreateIn`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.jobs.dispatcher`
- `cognitive_memory.jobs.dispatcher.BackgroundRuntime`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.FencingError`
- `cognitive_memory.strategy.fencing.WorkerLeaseManager`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cognition](../../service/cognitive_memory/cognition/__init__.md)
- [cognitive_memory.cognition.consolidate](../../service/cognitive_memory/cognition/consolidate.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.jobs.dispatcher](../../service/cognitive_memory/jobs/dispatcher.md)
- [cognitive_memory.strategy.fencing](../../service/cognitive_memory/strategy/fencing.md)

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

直接打开 [`service/tests/unit/test_worker_fencing.py`](../../../../service/tests/unit/test_worker_fencing.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
