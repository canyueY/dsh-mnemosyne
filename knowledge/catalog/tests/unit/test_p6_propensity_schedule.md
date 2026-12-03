# unit.test_p6_propensity_schedule

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p6_propensity_schedule.py`](../../../../service/tests/unit/test_p6_propensity_schedule.py) · 117 行 · hash `e895e9052e82`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p6_propensity_schedule.md` |
| 源码路径 | `service/tests/unit/test_p6_propensity_schedule.py` |
| 模块 | `unit.test_p6_propensity_schedule` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 117 |

## 2. 职责

P6: propensity/overlap fixtures + MetaController rank/reevaluate (no deploy).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `P6PropensityScheduleTests` | class | 19 | `class P6PropensityScheduleTests`  |
| `P6PropensityScheduleTests.setUp` | method | 20 | `def setUp(self) -> None`  |
| `P6PropensityScheduleTests.tearDown` | method | 27 | `def tearDown(self) -> None`  |
| `P6PropensityScheduleTests._seed_strategy` | method | 31 | `def _seed_strategy(self, name: str, scope: dict, rewards: list[float]) -> str`  |
| `P6PropensityScheduleTests.test_overlap_and_propensity_blend` | method | 47 | `def test_overlap_and_propensity_blend(self) -> None`  |
| `P6PropensityScheduleTests.test_rank_candidates_orders_by_propensity` | method | 60 | `def test_rank_candidates_orders_by_propensity(self) -> None`  |
| `P6PropensityScheduleTests.test_offline_eval_with_gate_persists_propensity` | method | 79 | `def test_offline_eval_with_gate_persists_propensity(self) -> None`  |
| `P6PropensityScheduleTests.test_meta_reevaluate_after_unlock` | method | 100 | `def test_meta_reevaluate_after_unlock(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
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

直接打开 [`service/tests/unit/test_p6_propensity_schedule.py`](../../../../service/tests/unit/test_p6_propensity_schedule.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
