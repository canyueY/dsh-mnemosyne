# cognitive_memory.security.context

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/security/context.py`](../../../../../service/src/cognitive_memory/security/context.py) · 36 行 · hash `6e417e1f029d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/security/context.md` |
| 源码路径 | `service/src/cognitive_memory/security/context.py` |
| 模块 | `cognitive_memory.security.context` |
| 分类 | `service/security` |
| 文档类型 | `service` |
| 行数 | 36 |

## 2. 职责

SecurityContext — object-level authorization envelope (P1).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SecurityContext` | class | 11 | `class SecurityContext`  |
| `SecurityContext.allows_bank` | method | 22 | `def allows_bank(self, requested_bank: str) -> bool` Cross-bank default deny unless bank matches or grant lists it. |
| `SecurityContext.allows_purpose` | method | 29 | `def allows_purpose(self, purpose: str) -> bool`  |
| `SecurityContext.to_dict` | method | 34 | `def to_dict(self) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.governance.access](../governance/access.md)
- [cognitive_memory.security.disclosure](disclosure.md)
- [cognitive_memory.visibility.service](../visibility/service.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/security/context.py`](../../../../../service/src/cognitive_memory/security/context.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
