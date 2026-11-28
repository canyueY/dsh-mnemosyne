# cognitive_memory.strategy

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/__init__.py`](../../../../../service/src/cognitive_memory/strategy/__init__.py) · 16 行 · hash `f2816e8b1bf1`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/__init__.py` |
| 模块 | `cognitive_memory.strategy` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 16 |

## 2. 职责

P5 Experience / Strategy / propensity / gated offline eval.

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.strategy.experience_store`
- `cognitive_memory.strategy.experience_store.ExperienceStore`
- `cognitive_memory.strategy.offline_eval`
- `cognitive_memory.strategy.offline_eval.run_offline_eval`
- `cognitive_memory.strategy.propensity`
- `cognitive_memory.strategy.propensity.compute_overlap`
- `cognitive_memory.strategy.propensity.compute_propensity`
- `cognitive_memory.strategy.strategy_store`
- `cognitive_memory.strategy.strategy_store.StrategyStore`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.strategy.experience_store](experience_store.md)
- [cognitive_memory.strategy.offline_eval](offline_eval.md)
- [cognitive_memory.strategy.propensity](propensity.md)
- [cognitive_memory.strategy.strategy_store](strategy_store.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_meta_task_queue](../../../tests/unit/test_meta_task_queue.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_off_policy_evaluation](../../../tests/unit/test_off_policy_evaluation.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/__init__.py`](../../../../../service/src/cognitive_memory/strategy/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
