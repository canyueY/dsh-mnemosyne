# cognitive_memory.fault.rollback

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/rollback.py`](../../../../../service/src/cognitive_memory/fault/rollback.py) · 112 行 · hash `fac9bb7ad7d9`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/rollback.md` |
| 源码路径 | `service/src/cognitive_memory/fault/rollback.py` |
| 模块 | `cognitive_memory.fault.rollback` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 112 |

## 2. 职责

P7 rollback drill — restore Claim state from lifecycle event log.

Only reverses known fault_repair / fault_inject mutations. Never invents Verified.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_lifecycle_events` | function | 14 | `def _lifecycle_events(db: Database, claim_id: str) -> list[dict[str, Any]]`  |
| `rollback_fault_repair` | function | 39 | `def rollback_fault_repair(db: Database, claim_id: str, *, execute: bool=False) -> dict[str, Any]` Plan (and optionally execute) rollback to pre-repair lifecycle. execute=False → dry plan only. execute=True → restore from_status of the latest fault_repair_* e… |

### `rollback_fault_repair`

Plan (and optionally execute) rollback to pre-repair lifecycle.

execute=False → dry plan only.
execute=True → restore from_status of the latest fault_repair_* event,
and force verification_status=unverified (never re-assert Verified).

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.fault.pipeline](pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_execution_receipts](../../../tests/unit/test_execution_receipts.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p9_claim_trial](../../../tests/unit/test_p9_claim_trial.md)
- [unit.test_staging_dedupe_rollback](../../../tests/unit/test_staging_dedupe_rollback.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/rollback.py`](../../../../../service/src/cognitive_memory/fault/rollback.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
