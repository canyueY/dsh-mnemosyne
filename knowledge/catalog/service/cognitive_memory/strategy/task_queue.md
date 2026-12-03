# cognitive_memory.strategy.task_queue

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/task_queue.py`](../../../../../service/src/cognitive_memory/strategy/task_queue.py) · 93 行 · hash `7ca42a957bbf`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/task_queue.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/task_queue.py` |
| 模块 | `cognitive_memory.strategy.task_queue` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 93 |

## 2. 职责

Durable MetaController scheduling on the existing task foundation.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `stamp` | function | 9 | `def stamp(value)`  |
| `MetaTaskQueue` | class | 13 | `class MetaTaskQueue`  |
| `MetaTaskQueue.__init__` | method | 14 | `def __init__(self, db)`  |
| `MetaTaskQueue.submit` | method | 18 | `def submit(self, *, trigger, target_refs=None, action='reflect', priority=0, deduplication_key=None, budget_ms=500, cooldown_seconds=60, max_retries=3, now=None)`  |
| `MetaTaskQueue.get` | method | 46 | `def get(self, tid)`  |
| `MetaTaskQueue.run_once` | method | 51 | `def run_once(self, *, now=None, handler=None)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.strategy.metacontroller`
- `cognitive_memory.strategy.metacontroller.schedule`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `json`
- `time`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.strategy.metacontroller](metacontroller.md)
- [cognitive_memory.tracing.service](../tracing/service.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_meta_task_queue](../../../tests/unit/test_meta_task_queue.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_meta_task_queue](../../../tests/unit/test_meta_task_queue.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/task_queue.py`](../../../../../service/src/cognitive_memory/strategy/task_queue.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
