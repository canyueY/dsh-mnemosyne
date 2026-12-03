# cognitive_memory.jobs.dispatcher

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/jobs/dispatcher.py`](../../../../../service/src/cognitive_memory/jobs/dispatcher.py) · 412 行 · hash `43d4ab359a79`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/jobs/dispatcher.md` |
| 源码路径 | `service/src/cognitive_memory/jobs/dispatcher.py` |
| 模块 | `cognitive_memory.jobs.dispatcher` |
| 分类 | `service/jobs` |
| 文档类型 | `service` |
| 行数 | 412 |

## 2. 职责

Outbox dispatcher + 任务 worker（至少一次投递 + 幂等消费）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 17 | `def _now() -> str`  |
| `_now_dt` | function | 21 | `def _now_dt() -> datetime`  |
| `BackgroundRuntime` | class | 25 | `class BackgroundRuntime`  |
| `BackgroundRuntime.__init__` | method | 26 | `def __init__(self, db: Database, bus: EventBus, service: MemoryService, *, poll_interval_ms: int=200, max_retries: int=5)`  |
| `BackgroundRuntime.start` | method | 62 | `def start(self) -> None`  |
| `BackgroundRuntime.stop` | method | 69 | `def stop(self, timeout: float=2.0) -> None`  |
| `BackgroundRuntime._loop` | method | 74 | `def _loop(self) -> None`  |
| `BackgroundRuntime.dispatch_outbox_once` | method | 87 | `def dispatch_outbox_once(self, limit: int=32) -> int`  |
| `BackgroundRuntime.ensure_lease` | method | 171 | `def ensure_lease(self, *, resource: str='consolidation') -> dict[str, Any]`  |
| `BackgroundRuntime.run_tasks_once` | method | 176 | `def run_tasks_once(self, limit: int=16) -> int`  |
| `BackgroundRuntime._handle_consolidation` | method | 257 | `def _handle_consolidation(self, payload: dict[str, Any]) -> None` 慢速通道 V1：把观察整理为 episodic 候选（规则式，可后续换 LLM）。 |
| `BackgroundRuntime._handle_promote` | method | 281 | `def _handle_promote(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_feedback_review` | method | 286 | `def _handle_feedback_review(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_change_detect` | method | 295 | `def _handle_change_detect(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_reevaluate` | method | 311 | `def _handle_reevaluate(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_emotion_extract` | method | 321 | `def _handle_emotion_extract(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_emotion_pattern_scan` | method | 342 | `def _handle_emotion_pattern_scan(self, payload: dict[str, Any]) -> None`  |
| `BackgroundRuntime._handle_pattern_scan` | method | 372 | `def _handle_pattern_scan(self, payload: dict[str, Any]) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.change_detect`
- `cognitive_memory.cognition.change_detect.detect_changes_for_observation`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.consolidate_observation`
- `cognitive_memory.cognition.emotion_extract`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_for_observation`
- `cognitive_memory.cognition.emotion_patterns`
- `cognitive_memory.cognition.emotion_patterns.scan_emotion_behavior_patterns`
- `cognitive_memory.cognition.persistence`
- `cognitive_memory.cognition.persistence.scan_persistence_patterns`
- `cognitive_memory.cognition.promote`
- `cognitive_memory.cognition.promote.maybe_promote`
- `cognitive_memory.cognition.reevaluate`
- `cognitive_memory.cognition.reevaluate.run_reevaluation`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.memory.shallow`
- `cognitive_memory.memory.shallow.maintain`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.WorkerLeaseManager`
- `cognitive_memory.strategy.fencing.assert_lease_writable`
- `cognitive_memory.strategy.task_queue`
- `cognitive_memory.strategy.task_queue.MetaTaskQueue`
- `cognitive_memory.strategy.watermarks`
- `cognitive_memory.strategy.watermarks.ConsumerWatermarkStore`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `json`
- `threading`
- `time`
- `typing`
- `typing.Any`
- `typing.Callable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.change_detect](../cognition/change_detect.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.cognition.emotion_patterns](../cognition/emotion_patterns.md)
- [cognitive_memory.cognition.persistence](../cognition/persistence.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.cognition.reevaluate](../cognition/reevaluate.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.events.bus](../events/bus.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.strategy.fencing](../strategy/fencing.md)
- [cognitive_memory.strategy.task_queue](../strategy/task_queue.md)
- [cognitive_memory.strategy.watermarks](../strategy/watermarks.md)

## 5. 被谁使用

- [cognitive_memory.bootstrap](../bootstrap.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/jobs/dispatcher.py`](../../../../../service/src/cognitive_memory/jobs/dispatcher.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
