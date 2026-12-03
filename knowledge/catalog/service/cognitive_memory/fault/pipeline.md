# cognitive_memory.fault.pipeline

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/pipeline.py`](../../../../../service/src/cognitive_memory/fault/pipeline.py) · 242 行 · hash `f3ae4524a4a3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/pipeline.md` |
| 源码路径 | `service/src/cognitive_memory/fault/pipeline.py` |
| 模块 | `cognitive_memory.fault.pipeline` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 242 |

## 2. 职责

Task-book P7 pipeline:

Invariant Violation → Earliest Deviation → Differential Trace → Minimal Reproduction
→ Candidate Root Cause → Patch → Targeted/Regression/Replay/Rollback → Governance

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_lifecycle_events` | function | 19 | `def _lifecycle_events(db: Database, claim_id: str) -> list[dict[str, Any]]`  |
| `run_fault_pipeline` | function | 44 | `def run_fault_pipeline(db: Database, *, claim_id: str, patch_fn: Callable[[], dict[str, Any]] \| None=None, auto_repair: bool=False, run_regression: bool=True, execute_rollback: bool=False) -> dict[str, Any]` Localize a Claim invariant break and optionally validate a repair patch. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.fault.invariants`
- `cognitive_memory.fault.invariants.check_claim_invariants`
- `cognitive_memory.fault.models`
- `cognitive_memory.fault.models.FaultStage`
- `cognitive_memory.fault.models.FaultStatus`
- `cognitive_memory.fault.repair`
- `cognitive_memory.fault.repair.repair_claim_invariant`
- `cognitive_memory.fault.rollback`
- `cognitive_memory.fault.rollback.rollback_fault_repair`
- `cognitive_memory.fault.store`
- `cognitive_memory.fault.store.FaultStore`
- `cognitive_memory.fault.validation`
- `cognitive_memory.fault.validation.regression_suite`
- `cognitive_memory.fault.validation.replay_repair`
- `cognitive_memory.fault.validation.reproduce`
- `cognitive_memory.fault.validation.snapshot_database`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `typing`
- `typing.Any`
- `typing.Callable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.fault.invariants](invariants.md)
- [cognitive_memory.fault.models](models.md)
- [cognitive_memory.fault.repair](repair.md)
- [cognitive_memory.fault.rollback](rollback.md)
- [cognitive_memory.fault.store](store.md)
- [cognitive_memory.fault.validation](validation.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.fault](__init__.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/pipeline.py`](../../../../../service/src/cognitive_memory/fault/pipeline.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
