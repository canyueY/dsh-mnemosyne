# cognitive_memory.governance

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/__init__.py`](../../../../../service/src/cognitive_memory/governance/__init__.py) · 43 行 · hash `7497d382ca49`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/governance/__init__.py` |
| 模块 | `cognitive_memory.governance` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 43 |

## 2. 职责

治理：Capability Gate / Access 执法 / Authority Cutover / 审计（不可由 Agent 自授权）。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.governance.access`
- `cognitive_memory.governance.access.AccessContext`
- `cognitive_memory.governance.access.resolve_access`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.CAPABILITIES`
- `cognitive_memory.governance.capability_gate.CapabilityLockedError`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.capability_gate.ensure_default_capabilities`
- `cognitive_memory.governance.capability_gate.list_capabilities`
- `cognitive_memory.governance.capability_gate.require_capability`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.governance.cutover`
- `cognitive_memory.governance.cutover.execute_cutover`
- `cognitive_memory.governance.cutover.preview_cutover`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.PolicyDeniedError`
- `cognitive_memory.governance.policy.assert_allow_forward`
- `cognitive_memory.governance.policy.assert_allow_store`
- `cognitive_memory.governance.policy.assert_allow_train`
- `cognitive_memory.governance.policy.extract_policy`
- `cognitive_memory.governance.policy.filter_forwardable_memories`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.access](access.md)
- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.governance.cutover](cutover.md)
- [cognitive_memory.governance.policy](policy.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/__init__.py`](../../../../../service/src/cognitive_memory/governance/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
