# cognitive_memory.cognition.schema_ops

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/schema_ops.py`](../../../../../service/src/cognitive_memory/cognition/schema_ops.py) · 374 行 · hash `80bac89942a6`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/schema_ops.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/schema_ops.py` |
| 模块 | `cognitive_memory.cognition.schema_ops` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 374 |

## 2. 职责

图式同化 / 顺应 / CognitiveChangePlan 应用（默认不自动 ACTIVE）。

P1.5：长期 Schema 变更经 LearningProposal + SCHEMA_MUTATION。
confirm=True 本身不是授权。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `assimilate_schema` | function | 22 | `def assimilate_schema(service: MemoryService, schema_id: str, *, memory_ids: list[str] \| None=None, note: str='', confirm: bool=False, preview: bool=False) -> dict[str, Any]` 将新经验关联到现有图式（补充 supporting 证据引用）。 默认只写入 LearningProposal（dry_run）；落盘需 confirm + SCHEMA_MUTATION。 |
| `accommodate_schema` | function | 118 | `def accommodate_schema(service: MemoryService, schema_id: str, *, memory_ids: list[str] \| None=None, counter_note: str='', propose_split: bool=True, confirm: bool=False, preview: bool=False) -> dict[str, Any]` 反例驱动：默认只生成 LearningProposal；落盘需 confirm + SCHEMA_MUTATION。 |
| `apply_cognitive_change_plan` | function | 232 | `def apply_cognitive_change_plan(service: MemoryService, plan_id: str, *, confirm: bool=False, preview: bool=False) -> dict[str, Any]` 应用认知变更计划。P1.5：confirm ≠ 授权；须 SCHEMA_MUTATION。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.schema_network`
- `cognitive_memory.cognition.schema_network.merge_schemas`
- `cognitive_memory.cognition.schema_network.split_schema`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.schema_governance`
- `cognitive_memory.governance.schema_governance.authorize_schema_mutation`
- `cognitive_memory.governance.schema_governance.proposal_payload`
- `cognitive_memory.governance.schema_governance.schema_transaction`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.schema_network](schema_network.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.governance.capability_gate](../governance/capability_gate.md)
- [cognitive_memory.governance.schema_governance](../governance/schema_governance.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/schema_ops.py`](../../../../../service/src/cognitive_memory/cognition/schema_ops.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
