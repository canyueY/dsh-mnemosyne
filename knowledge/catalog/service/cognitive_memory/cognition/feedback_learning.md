# cognitive_memory.cognition.feedback_learning

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/feedback_learning.py`](../../../../../service/src/cognitive_memory/cognition/feedback_learning.py) · 112 行 · hash `23a37f598d3a`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/feedback_learning.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/feedback_learning.py` |
| 模块 | `cognitive_memory.cognition.feedback_learning` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 112 |

## 2. 职责

Separate feedback provenance and utility from epistemic confidence.

All sources are recorded for attribution; none automatically verifies a fact.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `USER_EXPLICIT` | constant | 13 | `USER_EXPLICIT = 'user_explicit'`  |
| `OUTCOME` | constant | 14 | `OUTCOME = 'outcome'`  |
| `SELF_EVAL` | constant | 15 | `SELF_EVAL = 'self_eval'`  |
| `classify_feedback` | function | 18 | `def classify_feedback(*, source: str, useful: bool \| None=None, incorrect: bool \| None=None, outcome: str \| None=None, self_score: float \| None=None) -> dict[str, Any]` 返回统一的学习信号；未知来源降级为 self_eval。 |
| `apply_feedback_learning` | function | 52 | `def apply_feedback_learning(service: MemoryService, memory_id: str, *, source: str=USER_EXPLICIT, useful: bool \| None=None, incorrect: bool \| None=None, outcome: str \| None=None, self_score: float \| None=None, note: str='', producer: str='agent') -> dict[str, Any]` 记录一次学习信号；user_explicit 复用现有 feedback 闭环。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.FeedbackIn`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)

## 5. 被谁使用

- [cognitive_memory.cognition.attributed_feedback](attributed_feedback.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/feedback_learning.py`](../../../../../service/src/cognitive_memory/cognition/feedback_learning.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
