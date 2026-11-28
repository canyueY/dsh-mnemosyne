# cognitive_memory.memory.banks

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/memory/banks.py`](../../../../../service/src/cognitive_memory/memory/banks.py) · 145 行 · hash `181376a8812d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/memory/banks.md` |
| 源码路径 | `service/src/cognitive_memory/memory/banks.py` |
| 模块 | `cognitive_memory.memory.banks` |
| 分类 | `service/memory` |
| 文档类型 | `service` |
| 行数 | 145 |

## 2. 职责

Memory Bank 逻辑空间（E1.5）：Personal 默认；Shared/Public 不得污染 Personal。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MemoryBankId` | class | 10 | `class MemoryBankId`  |
| `DEFAULT_BANK` | constant | 19 | `DEFAULT_BANK = MemoryBankId.PERSONAL.value`  |
| `DEFAULT_SEARCH_BANKS` | constant | 22 | `DEFAULT_SEARCH_BANKS = (MemoryBankId.PERSONAL.value,)`  |
| `CROSS_POLLUTION_BANKS` | constant | 24 | `CROSS_POLLUTION_BANKS = frozenset({MemoryBankId.SHARED.value, MemoryBankId.PUBLIC.value})`  |
| `normalize_bank_id` | function | 71 | `def normalize_bank_id(raw: str \| None) -> str`  |
| `resolve_search_banks` | function | 78 | `def resolve_search_banks(requested: list[str] \| None) -> list[str]` None/空 → 仅 personal。显式传入才可包含 shared/public。 |
| `ensure_default_banks` | function | 90 | `def ensure_default_banks(db: Any) -> list[dict[str, Any]]`  |
| `list_banks` | function | 123 | `def list_banks(db: Any) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `enum`
- `enum.Enum`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.memory](__init__.md)
- [cognitive_memory.memory.shallow](shallow.md)
- [cognitive_memory.migration.interchange](../migration/interchange.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/memory/banks.py`](../../../../../service/src/cognitive_memory/memory/banks.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
