# cognitive_memory.governance.policy

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/policy.py`](../../../../../service/src/cognitive_memory/governance/policy.py) · 142 行 · hash `ce68a2da5e1c`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/policy.md` |
| 源码路径 | `service/src/cognitive_memory/governance/policy.py` |
| 模块 | `cognitive_memory.governance.policy` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 142 |

## 2. 职责

记忆策略执法：字段 ≠ 默认可信（ENGINEERING_CONSTRAINTS 原则二）。

metadata.policy（或顶层兼容键）:
  allow_store / allow_forward / allow_train / retain_until

默认：store=True, forward=False, train=False。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `PolicyDeniedError` | class | 16 | `class PolicyDeniedError`  |
| `PolicyDeniedError.__init__` | method | 17 | `def __init__(self, code: str, message: str, *, policy: dict[str, Any] \| None=None)`  |
| `_parse_ts` | function | 23 | `def _parse_ts(value: Any) -> datetime \| None`  |
| `extract_policy` | function | 42 | `def extract_policy(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `retention_expired` | function | 58 | `def retention_expired(policy: dict[str, Any], *, now: datetime \| None=None) -> bool`  |
| `assert_allow_store` | function | 66 | `def assert_allow_store(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `assert_allow_forward` | function | 83 | `def assert_allow_forward(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `assert_allow_train` | function | 100 | `def assert_allow_train(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `is_forwardable` | function | 117 | `def is_forwardable(metadata: dict[str, Any] \| None) -> bool`  |
| `filter_forwardable_memories` | function | 125 | `def filter_forwardable_memories(items: list[Any]) -> tuple[list[Any], list[dict[str, Any]]]` 返回 (可导出列表, 跳过说明)。items 需有 .metadata 或 dict metadata。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.governance](__init__.md)
- [cognitive_memory.governance.workspace](workspace.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.migration.export_interchange](../migration/export_interchange.md)
- [cognitive_memory.migration.interchange](../migration/interchange.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [security](../../../tests/security/__init__.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_off_policy_evaluation](../../../tests/unit/test_off_policy_evaluation.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/policy.py`](../../../../../service/src/cognitive_memory/governance/policy.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
