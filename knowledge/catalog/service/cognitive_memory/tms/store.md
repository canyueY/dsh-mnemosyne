# cognitive_memory.tms.store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tms/store.py`](../../../../../service/src/cognitive_memory/tms/store.py) · 167 行 · hash `8479fdc9d588`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tms/store.md` |
| 源码路径 | `service/src/cognitive_memory/tms/store.py` |
| 模块 | `cognitive_memory.tms.store` |
| 分类 | `service/tms` |
| 文档类型 | `service` |
| 行数 | 167 |

## 2. 职责

Optional SQLite persistence for TMS justifications / beliefs.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 15 | `def _now() -> str`  |
| `TmsStore` | class | 19 | `class TmsStore`  |
| `TmsStore.__init__` | method | 20 | `def __init__(self, db: Database) -> None`  |
| `TmsStore.persist_justification` | method | 39 | `def persist_justification(self, just: Justification) -> None`  |
| `TmsStore.persist_belief` | method | 69 | `def persist_belief(self, node_id: str, status: BeliefStatus, reason_codes: list[str] \| None=None) -> None`  |
| `TmsStore.add_and_persist` | method | 89 | `def add_and_persist(self, conclusion_id: str, premises: list[str], *, kind: str='support', reason: str='', actor: str='') -> dict[str, Any]`  |
| `TmsStore.get_belief` | method | 124 | `def get_belief(self, node_id: str) -> Belief` Prefer persisted belief (cross-instance), else in-memory engine. |
| `TmsStore.invalidate_node` | method | 143 | `def invalidate_node(self, node_id: str, *, reason: str='invalidated', actor: str='') -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tms.engine`
- `cognitive_memory.tms.engine.TruthMaintenanceEngine`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.Belief`
- `cognitive_memory.tms.models.BeliefStatus`
- `cognitive_memory.tms.models.Justification`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.tms.engine](engine.md)
- [cognitive_memory.tms.models](models.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.tms.tombstone](tombstone.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [support](../../../tests/support.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_execution_receipts](../../../tests/unit/test_execution_receipts.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_node_config](../../../tests/unit/test_node_config.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tms/store.py`](../../../../../service/src/cognitive_memory/tms/store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
