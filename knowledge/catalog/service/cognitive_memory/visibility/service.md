# cognitive_memory.visibility.service

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/visibility/service.py`](../../../../../service/src/cognitive_memory/visibility/service.py) · 112 行 · hash `470976879915`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/visibility/service.md` |
| 源码路径 | `service/src/cognitive_memory/visibility/service.py` |
| 模块 | `cognitive_memory.visibility.service` |
| 分类 | `service/visibility` |
| 文档类型 | `service` |
| 行数 | 112 |

## 2. 职责

Deterministic Visibility evaluation (P1) — fail closed, pre-retrieval.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CLAIM_SENSITIVE_FIELDS` | constant | 12 | `CLAIM_SENSITIVE_FIELDS = frozenset({'verification_status', 'evidence_refs', 'justifications', 'ast', 'content'})`  |
| `DEFAULT_PUBLIC_FIELDS` | constant | 15 | `DEFAULT_PUBLIC_FIELDS = frozenset({'claim_id', 'lifecycle_status', 'ast_version'})`  |
| `evaluate_visibility` | function | 18 | `def evaluate_visibility(principal: SecurityContext, *, object_ref: str, object_bank: str='personal', purpose: str='retrieve', requested_fields: Iterable[str] \| None=None, evidence_visible: bool=True, object_policy_allowed: bool=True, field_whitelist: Iterable[str] \| None=None) -> VisibilityResult` Permission-before-retrieval. Unknown → deny disclosure (fail closed). |
| `filter_and_justifications` | function | 97 | `def filter_and_justifications(justifications: list[dict[str, Any]], *, principal_can_see_all_and_parts: bool) -> list[dict[str, Any]]` AND justifications require full authorization; never stitch partial ANDs. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.visibility.models`
- `cognitive_memory.visibility.models.VisibilityDecision`
- `cognitive_memory.visibility.models.VisibilityResult`
- `typing`
- `typing.Any`
- `typing.Iterable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.security.context](../security/context.md)
- [cognitive_memory.visibility.models](models.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.security.disclosure](../security/disclosure.md)
- [cognitive_memory.visibility](__init__.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_memory_continuity_e2e](../../../tests/contract/test_memory_continuity_e2e.md)
- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/visibility/service.py`](../../../../../service/src/cognitive_memory/visibility/service.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
