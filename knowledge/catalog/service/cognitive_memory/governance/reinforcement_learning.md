# cognitive_memory.governance.reinforcement_learning

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/reinforcement_learning.py`](../../../../../service/src/cognitive_memory/governance/reinforcement_learning.py) · 157 行 · hash `cc54c6fd579f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/reinforcement_learning.md` |
| 源码路径 | `service/src/cognitive_memory/governance/reinforcement_learning.py` |
| 模块 | `cognitive_memory.governance.reinforcement_learning` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 157 |

## 2. 职责

强化学习：Experience 落盘 + 门控离线统计拟合；部署走 Strategy ACTIVE Gate。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `record_feedback_sample` | function | 16 | `def record_feedback_sample(db: Database, sample: dict[str, Any]) -> dict[str, Any]` RL-A：写入 first-class Experience（不训练）。无 Gate 要求。 |
| `run_offline_training` | function | 52 | `def run_offline_training(db: Database, request: dict[str, Any] \| None=None) -> dict[str, Any]` RL-B：离线统计拟合（propensity）— 默认 LOCKED；不 ACTIVE。 |
| `deploy_policy` | function | 129 | `def deploy_policy(db: Database, policy_id: str) -> dict[str, Any]` RL-C：将 Strategy 置 ACTIVE — 独立 Gate。policy_id = strategy_id。 |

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
- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.propensity`
- `cognitive_memory.strategy.propensity.compute_propensity`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.strategy.experience_store](../strategy/experience_store.md)
- [cognitive_memory.strategy.propensity](../strategy/propensity.md)
- [cognitive_memory.strategy.strategy_store](../strategy/strategy_store.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/reinforcement_learning.py`](../../../../../service/src/cognitive_memory/governance/reinforcement_learning.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
