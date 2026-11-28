# unit.test_p5_strategy

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p5_strategy.py`](../../../../service/tests/unit/test_p5_strategy.py) · 167 行 · hash `769ad6062a37`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p5_strategy.md` |
| 源码路径 | `service/tests/unit/test_p5_strategy.py` |
| 模块 | `unit.test_p5_strategy` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 167 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `P5StrategyTests` | class | 22 | `class P5StrategyTests`  |
| `P5StrategyTests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `P5StrategyTests.tearDown` | method | 30 | `def tearDown(self) -> None`  |
| `P5StrategyTests.test_experience_create_and_list` | method | 34 | `def test_experience_create_and_list(self) -> None`  |
| `P5StrategyTests.test_rl_feedback_persists_experience` | method | 48 | `def test_rl_feedback_persists_experience(self) -> None`  |
| `P5StrategyTests.test_strategy_propose_rejects_active` | method | 65 | `def test_strategy_propose_rejects_active(self) -> None`  |
| `P5StrategyTests.test_activate_locked_by_default` | method | 72 | `def test_activate_locked_by_default(self) -> None`  |
| `P5StrategyTests.test_activate_after_unlock` | method | 79 | `def test_activate_after_unlock(self) -> None`  |
| `P5StrategyTests.test_propensity_ungated` | method | 92 | `def test_propensity_ungated(self) -> None`  |
| `P5StrategyTests.test_offline_eval_locked_then_open` | method | 113 | `def test_offline_eval_locked_then_open(self) -> None`  |
| `P5StrategyTests.test_rl_train_and_deploy_remain_locked` | method | 138 | `def test_rl_train_and_deploy_remain_locked(self) -> None`  |
| `P5StrategyTests.test_metacontroller_reflect` | method | 146 | `def test_metacontroller_reflect(self) -> None`  |
| `P5StrategyTests.test_migration_012_tables_exist` | method | 152 | `def test_migration_012_tables_exist(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.governance.reinforcement_learning`
- `cognitive_memory.governance.reinforcement_learning.deploy_policy`
- `cognitive_memory.governance.reinforcement_learning.record_feedback_sample`
- `cognitive_memory.governance.reinforcement_learning.run_offline_training`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.metacontroller`
- `cognitive_memory.strategy.metacontroller.schedule`
- `cognitive_memory.strategy.offline_eval`
- `cognitive_memory.strategy.offline_eval.run_offline_eval`
- `cognitive_memory.strategy.propensity`
- `cognitive_memory.strategy.propensity.compute_overlap`
- `cognitive_memory.strategy.propensity.compute_propensity`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.governance.reinforcement_learning](../../service/cognitive_memory/governance/reinforcement_learning.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.strategy.experience_store](../../service/cognitive_memory/strategy/experience_store.md)
- [cognitive_memory.strategy.metacontroller](../../service/cognitive_memory/strategy/metacontroller.md)
- [cognitive_memory.strategy.offline_eval](../../service/cognitive_memory/strategy/offline_eval.md)
- [cognitive_memory.strategy.propensity](../../service/cognitive_memory/strategy/propensity.md)
- [cognitive_memory.strategy.strategy_store](../../service/cognitive_memory/strategy/strategy_store.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_p5_strategy.py`](../../../../service/tests/unit/test_p5_strategy.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
