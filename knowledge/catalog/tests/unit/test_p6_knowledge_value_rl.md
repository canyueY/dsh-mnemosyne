# unit.test_p6_knowledge_value_rl

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p6_knowledge_value_rl.py`](../../../../service/tests/unit/test_p6_knowledge_value_rl.py) · 129 行 · hash `e7d7934d567f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p6_knowledge_value_rl.md` |
| 源码路径 | `service/tests/unit/test_p6_knowledge_value_rl.py` |
| 模块 | `unit.test_p6_knowledge_value_rl` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 129 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `P6KnowledgeValueRlTests` | class | 24 | `class P6KnowledgeValueRlTests`  |
| `P6KnowledgeValueRlTests.setUp` | method | 25 | `def setUp(self) -> None`  |
| `P6KnowledgeValueRlTests.tearDown` | method | 31 | `def tearDown(self) -> None`  |
| `P6KnowledgeValueRlTests.test_claim_knowledge_requires_ids` | method | 35 | `def test_claim_knowledge_requires_ids(self) -> None`  |
| `P6KnowledgeValueRlTests.test_schema_demotion` | method | 44 | `def test_schema_demotion(self) -> None`  |
| `P6KnowledgeValueRlTests.test_knowledge_active_note` | method | 51 | `def test_knowledge_active_note(self) -> None`  |
| `P6KnowledgeValueRlTests.test_rl_train_and_deploy_gated_then_work` | method | 57 | `def test_rl_train_and_deploy_gated_then_work(self) -> None`  |
| `P6KnowledgeValueRlTests.test_value_advanced_and_adapt` | method | 83 | `def test_value_advanced_and_adapt(self) -> None`  |
| `P6KnowledgeValueRlTests.test_migration_014` | method | 115 | `def test_migration_014(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.governance.reinforcement_learning`
- `cognitive_memory.governance.reinforcement_learning.deploy_policy`
- `cognitive_memory.governance.reinforcement_learning.run_offline_training`
- `cognitive_memory.governance.value_system`
- `cognitive_memory.governance.value_system.adapt_value_model`
- `cognitive_memory.governance.value_system.run_advanced_value_evaluation`
- `cognitive_memory.knowledge.store`
- `cognitive_memory.knowledge.store.KnowledgeStore`
- `cognitive_memory.knowledge.validator`
- `cognitive_memory.knowledge.validator.validate_knowledge`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.governance.reinforcement_learning](../../service/cognitive_memory/governance/reinforcement_learning.md)
- [cognitive_memory.governance.value_system](../../service/cognitive_memory/governance/value_system.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.strategy.experience_store](../../service/cognitive_memory/strategy/experience_store.md)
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

直接打开 [`service/tests/unit/test_p6_knowledge_value_rl.py`](../../../../service/tests/unit/test_p6_knowledge_value_rl.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
