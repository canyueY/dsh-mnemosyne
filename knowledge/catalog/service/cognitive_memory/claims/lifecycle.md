# cognitive_memory.claims.lifecycle

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/lifecycle.py`](../../../../../service/src/cognitive_memory/claims/lifecycle.py) · 181 行 · hash `7146149d38d8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/lifecycle.md` |
| 源码路径 | `service/src/cognitive_memory/claims/lifecycle.py` |
| 模块 | `cognitive_memory.claims.lifecycle` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 181 |

## 2. 职责

Claim lifecycle transitions — single gate (P1 rules, in-memory).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ClaimLifecycle` | class | 12 | `class ClaimLifecycle`  |
| `TransitionResult` | class | 79 | `class TransitionResult`  |
| `ClaimLifecycleEngine` | class | 92 | `class ClaimLifecycleEngine`  |
| `ClaimLifecycleEngine.__init__` | method | 93 | `def __init__(self) -> None`  |
| `ClaimLifecycleEngine.get` | method | 97 | `def get(self, claim_id: str) -> ClaimLifecycle`  |
| `ClaimLifecycleEngine.transition_claim` | method | 100 | `def transition_claim(self, claim_id: str, target_status: ClaimLifecycle \| str, *, reason: str, evidence_refs: list[str] \| None=None, policy_version: str='claim.lifecycle.v1', actor: str='', authorized: bool=True) -> TransitionResult`  |
| `ClaimLifecycleEngine.history` | method | 179 | `def history(self, claim_id: str) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `enum`
- `enum.Enum`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.claims](__init__.md)
- [cognitive_memory.claims.store](store.md)
- [cognitive_memory.fault.repair](../fault/repair.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_clean_bank_lifecycle](../../../tests/contract/test_clean_bank_lifecycle.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_p9_claim_dry_run](../../../tests/unit/test_p9_claim_dry_run.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/lifecycle.py`](../../../../../service/src/cognitive_memory/claims/lifecycle.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
