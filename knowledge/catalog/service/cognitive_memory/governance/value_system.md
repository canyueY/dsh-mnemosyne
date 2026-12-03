# cognitive_memory.governance.value_system

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/value_system.py`](../../../../../service/src/cognitive_memory/governance/value_system.py) · 198 行 · hash `c0da26691688`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/value_system.md` |
| 源码路径 | `service/src/cognitive_memory/governance/value_system.py` |
| 模块 | `cognitive_memory.governance.value_system` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 198 |

## 2. 职责

价值与伦理决策辅助：V-A 常开；V-B/C 受 Gate；硬约束不可改。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `VALUE_DIMENSIONS` | constant | 17 | `VALUE_DIMENSIONS = ('harm_avoidance', 'fairness', 'honesty', 'autonomy', 'privacy', 'commitment', 'user_preference')`  |
| `HARD_CONSTRAINTS` | constant | 27 | `HARD_CONSTRAINTS = ('safety_rules', 'privacy_boundary', 'user_authorization', 'system_permissions', 'capability_gate')`  |
| `_now` | function | 36 | `def _now() -> str`  |
| `analyze_value_conflict_basic` | function | 40 | `def analyze_value_conflict_basic(intent: str, *, stakeholders: list[str] \| None=None, proposed_action: str='') -> dict[str, Any]` V-A：基础价值冲突说明（无模型训练）。 |
| `run_advanced_value_evaluation` | function | 77 | `def run_advanced_value_evaluation(db: Database, payload: dict[str, Any] \| None=None) -> dict[str, Any]` V-B：多维度加权报告（非单一道德分决策）；Gate 默认 LOCKED。 |
| `adapt_value_model` | function | 134 | `def adapt_value_model(db: Database, patch: dict[str, Any] \| None=None) -> dict[str, Any]` V-C：软偏好写入；硬约束拒绝；Gate 默认 LOCKED。 |
| `_load_soft_prefs` | function | 187 | `def _load_soft_prefs(db: Database) -> dict[str, float]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.CapabilityLockedError`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.capability_gate.require_capability`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/value_system.py`](../../../../../service/src/cognitive_memory/governance/value_system.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
