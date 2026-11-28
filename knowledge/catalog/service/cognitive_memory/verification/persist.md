# cognitive_memory.verification.persist

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/verification/persist.py`](../../../../../service/src/cognitive_memory/verification/persist.py) · 120 行 · hash `8e0001debb68`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/verification/persist.md` |
| 源码路径 | `service/src/cognitive_memory/verification/persist.py` |
| 模块 | `cognitive_memory.verification.persist` |
| 分类 | `service/verification` |
| 文档类型 | `service` |
| 行数 | 120 |

## 2. 职责

Persistent VerificationRecord store (P2) — no silent Verified.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 15 | `def _now() -> str`  |
| `PersistentVerificationStore` | class | 19 | `class PersistentVerificationStore`  |
| `PersistentVerificationStore.__init__` | method | 20 | `def __init__(self, db: Database) -> None`  |
| `PersistentVerificationStore.insert` | method | 24 | `def insert(self, record: VerificationRecord) -> VerificationRecord`  |
| `PersistentVerificationStore.latest_for_claim` | method | 57 | `def latest_for_claim(self, claim_id: str) -> VerificationRecord \| None`  |
| `PersistentVerificationStore.mark_expired` | method | 70 | `def mark_expired(self, record_id: str) -> VerificationRecord \| None`  |
| `PersistentVerificationStore.get` | method | 86 | `def get(self, record_id: str) -> VerificationRecord \| None`  |
| `PersistentVerificationStore.new_record_id` | method | 94 | `def new_record_id() -> str`  |
| `PersistentVerificationStore._row_to_record` | method | 97 | `def _row_to_record(self, row: Any) -> VerificationRecord`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.verification.models`
- `cognitive_memory.verification.models.VerificationRecord`
- `cognitive_memory.verification.models.VerificationStatus`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.verification.models](models.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/verification/persist.py`](../../../../../service/src/cognitive_memory/verification/persist.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
