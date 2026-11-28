# cognitive_memory.cognition.promote

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/promote.py`](../../../../../service/src/cognitive_memory/cognition/promote.py) · 113 行 · hash `96932c96ecc0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/promote.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/promote.py` |
| 模块 | `cognitive_memory.cognition.promote` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 113 |

## 2. 职责

慢速通道：候选晋升（E2.3 条件显式化）。禁止静默 ACTIVE。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `evaluate_promotion` | function | 43 | `def evaluate_promotion(data: dict[str, Any]) -> dict[str, Any]` 只评估、不写库。返回 matched 规则 id 列表。 |
| `maybe_promote` | function | 63 | `def maybe_promote(service: MemoryService, memory_id: str) -> bool`  |
| `_maybe_promote` | function | 68 | `def _maybe_promote(service: MemoryService, memory_id: str) -> bool`  |
| `maybe_promote_with_feedback` | function | 108 | `def maybe_promote_with_feedback(service: MemoryService, memory_id: str, *, useful_count: int) -> bool` feedback → promote 闭环入口：把 useful 计数注入评估。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.loops`
- `cognitive_memory.cognition.loops._current`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.memory.shallow`
- `cognitive_memory.memory.shallow.stage_at`
- `cognitive_memory.verification.assessment`
- `cognitive_memory.verification.assessment.assess_evidence`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.loops](loops.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.verification.assessment](../verification/assessment.md)

## 5. 被谁使用

- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/cognitive/fixtures/golden_samples.json](../../../tests/cognitive/fixtures/golden_samples.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_feedback_promote_loop](../../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/promote.py`](../../../../../service/src/cognitive_memory/cognition/promote.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
