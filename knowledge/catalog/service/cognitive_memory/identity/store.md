# cognitive_memory.identity.store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/identity/store.py`](../../../../../service/src/cognitive_memory/identity/store.py) · 160 行 · hash `8c09585a9a2e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/identity/store.md` |
| 源码路径 | `service/src/cognitive_memory/identity/store.py` |
| 模块 | `cognitive_memory.identity.store` |
| 分类 | `service/identity` |
| 文档类型 | `service` |
| 行数 | 160 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 12 | `def _now() -> str`  |
| `_row_to_principal` | function | 16 | `def _row_to_principal(row: Any) -> Principal`  |
| `ensure_default_principals` | function | 35 | `def ensure_default_principals(db: Any, *, node_id: str='local-node') -> list[Principal]` 幂等写入本 Node 默认主体：node / user / agent(dsh)。 |
| `upsert_principal` | function | 69 | `def upsert_principal(db: Any, body: PrincipalUpsert) -> Principal`  |
| `get_principal` | function | 120 | `def get_principal(db: Any, principal_id: str) -> Principal \| None`  |
| `list_principals` | function | 131 | `def list_principals(db: Any, *, kind: PrincipalKind \| str \| None=None, limit: int=200) -> list[Principal]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.identity.models`
- `cognitive_memory.identity.models.Principal`
- `cognitive_memory.identity.models.PrincipalKind`
- `cognitive_memory.identity.models.PrincipalUpsert`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.identity.models](models.md)
- [cognitive_memory.storage.ids](../storage/ids.md)

## 5. 被谁使用

- [cognitive_memory.identity](__init__.md)
- [cognitive_memory.identity.grants](grants.md)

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

直接打开 [`service/src/cognitive_memory/identity/store.py`](../../../../../service/src/cognitive_memory/identity/store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
