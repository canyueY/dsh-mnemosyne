# cognitive_memory.strategy.metacontroller

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/metacontroller.py`](../../../../../service/src/cognitive_memory/strategy/metacontroller.py) · 186 行 · hash `e1cb5b4401f6`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/metacontroller.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/metacontroller.py` |
| 模块 | `cognitive_memory.strategy.metacontroller` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 186 |

## 2. 职责

Bounded MetaController — schedule / recommend only.

Never silent-activates Strategy. activate_if_authorized still hits RL_POLICY_DEPLOYMENT.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `schedule` | function | 19 | `def schedule(db: Database, *, action: str='reflect', strategy_id: str \| None=None, ab_experiment: bool=False) -> dict[str, Any]` Actions: - reflect: list proposed/experimental - reevaluate: gated offline_eval for one strategy - reevaluate_all: offline_eval each experimental (still gated p… |

### `schedule`

Actions:
- reflect: list proposed/experimental
- reevaluate: gated offline_eval for one strategy
- reevaluate_all: offline_eval each experimental (still gated per call)
- propose_retire: retire a non-active strategy
- recommend_activate: propensity-based recommendation (no status change)
- activate_if_authorized: StrategyStore.activate (Gate required)
- ab_assign: optional strategy A/B exposure (BANDIT gate)

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.ab_experiment`
- `cognitive_memory.governance.ab_experiment.STRATEGY_EXPERIMENT`
- `cognitive_memory.governance.ab_experiment.assign_arm`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.offline_eval`
- `cognitive_memory.strategy.offline_eval.run_offline_eval`
- `cognitive_memory.strategy.propensity`
- `cognitive_memory.strategy.propensity.compute_propensity`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.ab_experiment](../governance/ab_experiment.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.strategy.experience_store](experience_store.md)
- [cognitive_memory.strategy.offline_eval](offline_eval.md)
- [cognitive_memory.strategy.propensity](propensity.md)
- [cognitive_memory.strategy.strategy_store](strategy_store.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.metacognition](../cognition/metacognition.md)
- [cognitive_memory.strategy.task_queue](task_queue.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/metacontroller.py`](../../../../../service/src/cognitive_memory/strategy/metacontroller.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
