# unit.test_p5_ab_metacontroller

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p5_ab_metacontroller.py`](../../../../service/tests/unit/test_p5_ab_metacontroller.py) · 115 行 · hash `b8851837a361`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p5_ab_metacontroller.md` |
| 源码路径 | `service/tests/unit/test_p5_ab_metacontroller.py` |
| 模块 | `unit.test_p5_ab_metacontroller` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 115 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `P5AbMetaTests` | class | 22 | `class P5AbMetaTests`  |
| `P5AbMetaTests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `P5AbMetaTests.tearDown` | method | 28 | `def tearDown(self) -> None`  |
| `P5AbMetaTests._unlock_bandit` | method | 32 | `def _unlock_bandit(self) -> None`  |
| `P5AbMetaTests.test_ab_locked_by_default` | method | 41 | `def test_ab_locked_by_default(self) -> None`  |
| `P5AbMetaTests.test_ab_assign_outcome_report` | method | 48 | `def test_ab_assign_outcome_report(self) -> None`  |
| `P5AbMetaTests.test_resolve_semantic_assist_arm` | method | 63 | `def test_resolve_semantic_assist_arm(self) -> None`  |
| `P5AbMetaTests.test_meta_recommend_and_retire` | method | 76 | `def test_meta_recommend_and_retire(self) -> None`  |
| `P5AbMetaTests.test_meta_reevaluate_all_locked` | method | 95 | `def test_meta_reevaluate_all_locked(self) -> None`  |
| `P5AbMetaTests.test_migration_013` | method | 101 | `def test_migration_013(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.ab_experiment`
- `cognitive_memory.governance.ab_experiment.SEMANTIC_ASSIST_EXPERIMENT`
- `cognitive_memory.governance.ab_experiment.assign_arm`
- `cognitive_memory.governance.ab_experiment.record_outcome`
- `cognitive_memory.governance.ab_experiment.report`
- `cognitive_memory.governance.ab_experiment.resolve_semantic_assist_arm`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.metacontroller`
- `cognitive_memory.strategy.metacontroller.schedule`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.ab_experiment](../../service/cognitive_memory/governance/ab_experiment.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.strategy.experience_store](../../service/cognitive_memory/strategy/experience_store.md)
- [cognitive_memory.strategy.metacontroller](../../service/cognitive_memory/strategy/metacontroller.md)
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

直接打开 [`service/tests/unit/test_p5_ab_metacontroller.py`](../../../../service/tests/unit/test_p5_ab_metacontroller.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
