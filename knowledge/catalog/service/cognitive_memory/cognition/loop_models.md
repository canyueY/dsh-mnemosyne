# cognitive_memory.cognition.loop_models

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/loop_models.py`](../../../../../service/src/cognitive_memory/cognition/loop_models.py) · 99 行 · hash `06ad629b1dd4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/loop_models.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/loop_models.py` |
| 模块 | `cognitive_memory.cognition.loop_models` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 99 |

## 2. 职责

Executable, deliberately bounded contracts for the two cognitive loops.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `Contract` | class | 6 | `class Contract`  |
| `Action` | class | 10 | `class Action`  |
| `CognitiveTask` | class | 18 | `class CognitiveTask`  |
| `CognitiveTask.distinct_actions` | method | 29 | `def distinct_actions(self)`  |
| `ExecutableRule` | class | 35 | `class ExecutableRule`  |
| `ValidationCase` | class | 45 | `class ValidationCase`  |
| `ValidationSuite` | class | 52 | `class ValidationSuite`  |
| `ValidationSuite.partitions` | method | 59 | `def partitions(self)`  |
| `LearningProposal` | class | 71 | `class LearningProposal`  |
| `ProfileHypothesis` | class | 80 | `class ProfileHypothesis`  |
| `TaskFeedback` | class | 92 | `class TaskFeedback`  |

## 4. 导入与依赖

原始导入：

- `pydantic`
- `pydantic.BaseModel`
- `pydantic.ConfigDict`
- `pydantic.Field`
- `pydantic.model_validator`
- `typing`
- `typing.Any`
- `typing.Literal`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.attributed_feedback](attributed_feedback.md)
- [cognitive_memory.cognition.loops](loops.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/loop_models.py`](../../../../../service/src/cognitive_memory/cognition/loop_models.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
