# cognitive_memory.cognition.loops

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/loops.py`](../../../../../service/src/cognitive_memory/cognition/loops.py) · 353 行 · hash `fe60f3e54064`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/loops.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/loops.py` |
| 模块 | `cognitive_memory.cognition.loops` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 353 |

## 2. 职责

Task and learning loops. No network/model calls and no arbitrary code execution.

Executable schemas use explicit JSON equality conditions. Evaluation re-runs the
same decision engine on preregistered cases, never accepts a caller's pass flag.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_json` | function | 20 | `def _json(value)`  |
| `_digest` | function | 24 | `def _digest(value)`  |
| `_now` | function | 28 | `def _now()`  |
| `_id` | function | 32 | `def _id(prefix)`  |
| `_matches` | function | 36 | `def _matches(conditions, context)`  |
| `_current` | function | 40 | `def _current(start, end)`  |
| `CognitiveLoops` | class | 49 | `class CognitiveLoops`  |
| `CognitiveLoops.__init__` | method | 50 | `def __init__(self, service)`  |
| `CognitiveLoops._snapshot` | method | 57 | `def _snapshot(self, task, overlay=None)` Complete dependency snapshot, including missing refs and counterevidence. |
| `CognitiveLoops._claim_ready` | method | 92 | `def _claim_ready(self, cid, task, snapshot)`  |
| `CognitiveLoops._decide` | method | 112 | `def _decide(self, task, snapshot)`  |
| `CognitiveLoops._unknown` | method | 170 | `def _unknown(reason, steps, checks)`  |
| `CognitiveLoops.run` | method | 174 | `def run(self, task: CognitiveTask)`  |
| `CognitiveLoops.register_suite` | method | 191 | `def register_suite(self, suite: ValidationSuite)`  |
| `CognitiveLoops.record_result` | method | 200 | `def record_result(self, run_id: str, feedback: TaskFeedback)`  |
| `CognitiveLoops.propose` | method | 214 | `def propose(self, proposal: LearningProposal)`  |
| `CognitiveLoops.get_update` | method | 249 | `def get_update(self, update_id)`  |
| `CognitiveLoops._evaluate` | method | 254 | `def _evaluate(self, update)`  |
| `CognitiveLoops.evaluate` | method | 290 | `def evaluate(self, update_id)`  |
| `CognitiveLoops.apply` | method | 301 | `def apply(self, update_id, *, confirm=False)`  |
| `CognitiveLoops.rollback` | method | 321 | `def rollback(self, update_id, *, confirm=False)`  |
| `CognitiveLoops.record_profile` | method | 340 | `def record_profile(self, profile: ProfileHypothesis)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.loop_models`
- `cognitive_memory.cognition.loop_models.CognitiveTask`
- `cognitive_memory.cognition.loop_models.ExecutableRule`
- `cognitive_memory.cognition.loop_models.LearningProposal`
- `cognitive_memory.cognition.loop_models.ProfileHypothesis`
- `cognitive_memory.cognition.loop_models.TaskFeedback`
- `cognitive_memory.cognition.loop_models.ValidationSuite`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.schema_governance`
- `cognitive_memory.governance.schema_governance.authorize_schema_mutation`
- `cognitive_memory.verification.assessment`
- `cognitive_memory.verification.assessment.assess_evidence`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `hashlib.sha256`
- `json`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.loop_models](loop_models.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.governance.schema_governance](../governance/schema_governance.md)
- [cognitive_memory.verification.assessment](../verification/assessment.md)

## 5. 被谁使用

- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.promote](promote.md)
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

直接打开 [`service/src/cognitive_memory/cognition/loops.py`](../../../../../service/src/cognitive_memory/cognition/loops.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
