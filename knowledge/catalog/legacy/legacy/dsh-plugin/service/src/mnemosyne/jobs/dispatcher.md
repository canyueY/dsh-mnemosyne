# legacy.dsh-plugin.service.src.mnemosyne.jobs.dispatcher

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.py) · 222 行 · hash `ec869edbda1d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.jobs.dispatcher` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 222 |

## 2. 职责

Outbox dispatcher + 任务 worker（至少一次投递 + 幂等消费）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 17 | `def _now() -> str`  |
| `_now_dt` | function | 21 | `def _now_dt() -> datetime`  |
| `BackgroundRuntime` | class | 25 | `class BackgroundRuntime`  |
| `BackgroundRuntime.__init__` | method | 26 | `def __init__(self, db: Database, bus: EventBus, service: MemoryService, *, poll_interval_ms: int=200, max_retries: int=5)`  |
| `BackgroundRuntime.start` | method | 48 | `def start(self) -> None`  |
| `BackgroundRuntime.stop` | method | 55 | `def stop(self, timeout: float=2.0) -> None`  |
| `BackgroundRuntime._loop` | method | 60 | `def _loop(self) -> None`  |
| `BackgroundRuntime.dispatch_outbox_once` | method | 69 | `def dispatch_outbox_once(self, limit: int=32) -> int`  |
| `BackgroundRuntime.run_tasks_once` | method | 151 | `def run_tasks_once(self, limit: int=16) -> int`  |
| `BackgroundRuntime._handle_consolidation` | method | 203 | `def _handle_consolidation(self, payload: dict[str, Any]) -> None` 慢速通道 V1：把观察整理为 episodic 候选（规则式，可后续换 LLM）。 |
| `BackgroundRuntime._handle_promote` | method | 209 | `def _handle_promote(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_feedback_review` | method | 214 | `def _handle_feedback_review(self, payload: dict[str, Any]) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `json`
- `mnemosyne.cognition.consolidate`
- `mnemosyne.cognition.consolidate.consolidate_observation`
- `mnemosyne.cognition.promote`
- `mnemosyne.cognition.promote.maybe_promote`
- `mnemosyne.core.service`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryUpdateIn`
- `mnemosyne.events.bus`
- `mnemosyne.events.bus.EventBus`
- `mnemosyne.storage.db`
- `mnemosyne.storage.db.Database`
- `threading`
- `time`
- `typing`
- `typing.Any`
- `typing.Callable`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [recovery.test_outbox_recovery](../../../../../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_memory_service](../../../../../../../tests/unit/test_memory_service.md)
- [unit.test_review_fixes_f0x](../../../../../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../../../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/jobs/dispatcher.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
