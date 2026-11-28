# cognitive_memory.evidence.store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/evidence/store.py`](../../../../../service/src/cognitive_memory/evidence/store.py) · 146 行 · hash `606ea2577a10`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/evidence/store.md` |
| 源码路径 | `service/src/cognitive_memory/evidence/store.py` |
| 模块 | `cognitive_memory.evidence.store` |
| 分类 | `service/evidence` |
| 文档类型 | `service` |
| 行数 | 146 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 11 | `def _now() -> str`  |
| `_loads` | function | 15 | `def _loads(raw: Any, default: Any) -> Any`  |
| `_row_to_record` | function | 26 | `def _row_to_record(row: Any) -> EvidenceRecord`  |
| `attach_evidence` | function | 59 | `def attach_evidence(db: Any, body: EvidenceAttachIn) -> EvidenceRecord`  |
| `list_evidence_for_memory` | function | 125 | `def list_evidence_for_memory(db: Any, memory_id: str) -> list[EvidenceRecord]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.evidence.models`
- `cognitive_memory.evidence.models.EvidenceAttachIn`
- `cognitive_memory.evidence.models.EvidenceRecord`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.evidence.models](models.md)

## 5. 被谁使用

- [cognitive_memory.evidence](__init__.md)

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

直接打开 [`service/src/cognitive_memory/evidence/store.py`](../../../../../service/src/cognitive_memory/evidence/store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
