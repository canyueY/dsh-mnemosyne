# cognitive_memory.cognition.attributed_feedback

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/attributed_feedback.py`](../../../../../service/src/cognitive_memory/cognition/attributed_feedback.py) · 276 行 · hash `4740412f5dca`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/attributed_feedback.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/attributed_feedback.py` |
| 模块 | `cognitive_memory.cognition.attributed_feedback` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 276 |

## 2. 职责

归因反馈 → 有限策略学习（E13）。

满意/自评/重复 task_success 可记 utility，不改 verification。
训练与评估根来源重叠 → 拒绝污染采用。
公开合成收益标 not_measured，不宣称真实 heldout 效果。
采用/回滚检查权限与 CAS，无半采用。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 26 | `def _now() -> str`  |
| `map_execution_to_task_feedback` | function | 30 | `def map_execution_to_task_feedback(*, outcome: str \| None, satisfaction: bool \| None=None, self_eval_passed: bool \| None=None, repeated_task_success: bool=False, attribution_evidence: list[str] \| None=None) -> dict[str, Any]` 真实回执映射 TaskFeedback；默认归因 unresolved。 |
| `LimitedStrategyLearner` | class | 94 | `class LimitedStrategyLearner`  |
| `LimitedStrategyLearner.__init__` | method | 95 | `def __init__(self, db: Database) -> None`  |
| `LimitedStrategyLearner.shadow_evaluate` | method | 99 | `def shadow_evaluate(self, *, strategy_id: str, train_root_sources: list[str], eval_root_sources: list[str], synthetic_gain: float \| None=None, suite_passed: bool=True, expected_version: int=1, actor: str='node', authorized: bool=True) -> dict[str, Any]`  |
| `LimitedStrategyLearner.adopt` | method | 178 | `def adopt(self, candidate_id: str, *, expected_version: int, authorized: bool=True, current_version: int \| None=None) -> dict[str, Any]`  |
| `LimitedStrategyLearner.rollback` | method | 232 | `def rollback(self, candidate_id: str, *, expected_version: int, authorized: bool=True, current_version: int \| None=None) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.feedback_learning`
- `cognitive_memory.cognition.feedback_learning.SELF_EVAL`
- `cognitive_memory.cognition.feedback_learning.USER_EXPLICIT`
- `cognitive_memory.cognition.feedback_learning.classify_feedback`
- `cognitive_memory.cognition.loop_models`
- `cognitive_memory.cognition.loop_models.TaskFeedback`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.feedback_learning](feedback_learning.md)
- [cognitive_memory.cognition.loop_models](loop_models.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/attributed_feedback.py`](../../../../../service/src/cognitive_memory/cognition/attributed_feedback.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
