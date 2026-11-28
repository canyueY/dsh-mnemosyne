# unit.test_attributed_feedback_learning

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_attributed_feedback_learning.py`](../../../../service/tests/unit/test_attributed_feedback_learning.py) · 107 行 · hash `9eb090e00aa8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_attributed_feedback_learning.md` |
| 源码路径 | `service/tests/unit/test_attributed_feedback_learning.py` |
| 模块 | `unit.test_attributed_feedback_learning` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 107 |

## 2. 职责

E13 AC44–AC46：归因反馈与有限策略学习。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AttributedFeedbackLearningTests` | class | 16 | `class AttributedFeedbackLearningTests`  |
| `AttributedFeedbackLearningTests.setUp` | method | 17 | `def setUp(self) -> None`  |
| `AttributedFeedbackLearningTests.tearDown` | method | 22 | `def tearDown(self) -> None`  |
| `AttributedFeedbackLearningTests.test_ac44` | method | 26 | `def test_ac44(self) -> None` 满意、自评、重复 task_success → utility 可记，verification 不变，归因 unresolved。 |
| `AttributedFeedbackLearningTests.test_ac45` | method | 40 | `def test_ac45(self) -> None` 训练与评估根来源重叠 → 拒绝污染采用；合成收益不宣称真实效果。 |
| `AttributedFeedbackLearningTests.test_ac46` | method | 69 | `def test_ac46(self) -> None` 候选测试通过后版本变化 → 采用/回滚仍 CAS，无半采用。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cognition.attributed_feedback`
- `cognitive_memory.cognition.attributed_feedback.LimitedStrategyLearner`
- `cognitive_memory.cognition.attributed_feedback.map_execution_to_task_feedback`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cognition.attributed_feedback](../../service/cognitive_memory/cognition/attributed_feedback.md)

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

直接打开 [`service/tests/unit/test_attributed_feedback_learning.py`](../../../../service/tests/unit/test_attributed_feedback_learning.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
