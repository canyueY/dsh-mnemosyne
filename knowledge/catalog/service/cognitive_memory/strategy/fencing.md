# cognitive_memory.strategy.fencing

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/fencing.py`](../../../../../service/src/cognitive_memory/strategy/fencing.py) · 139 行 · hash `7d375c6bae8d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/fencing.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/fencing.py` |
| 模块 | `cognitive_memory.strategy.fencing` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 139 |

## 2. 职责

Worker 租约 fencing（E11）。

真实数据写入必须检查租约代次；过期 worker 即使处理器仍运行也不能写。
最终 task UPDATE 成功 ≠ 写入已受保护。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `FencingError` | class | 18 | `class FencingError`  |
| `FencingError.__init__` | method | 19 | `def __init__(self, code: str, message: str) -> None`  |
| `_now` | function | 24 | `def _now() -> str`  |
| `WorkerLeaseManager` | class | 28 | `class WorkerLeaseManager`  |
| `WorkerLeaseManager.__init__` | method | 29 | `def __init__(self, db: Database) -> None`  |
| `WorkerLeaseManager.acquire` | method | 33 | `def acquire(self, *, worker_id: str \| None=None, resource: str='consolidation') -> dict[str, Any]`  |
| `WorkerLeaseManager.get` | method | 65 | `def get(self, resource: str='consolidation') -> dict[str, Any] \| None`  |
| `WorkerLeaseManager.commit_artifact` | method | 74 | `def commit_artifact(self, *, fencing_token: str, expected_generation: int, artifact: dict[str, Any], resource: str='consolidation') -> dict[str, Any]` 真实产物提交：写层 fencing，不只最终 task UPDATE。 |
| `assert_lease_writable` | function | 120 | `def assert_lease_writable(db: Database, *, fencing_token: str, expected_generation: int \| None, resource: str='consolidation') -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `secrets`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive_memory.strategy.watermarks](watermarks.md)
- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/fencing.py`](../../../../../service/src/cognitive_memory/strategy/fencing.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
