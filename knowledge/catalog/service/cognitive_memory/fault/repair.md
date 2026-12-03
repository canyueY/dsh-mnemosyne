# cognitive_memory.fault.repair

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/repair.py`](../../../../../service/src/cognitive_memory/fault/repair.py) · 144 行 · hash `5bf81937128c`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/repair.md` |
| 源码路径 | `service/src/cognitive_memory/fault/repair.py` |
| 模块 | `cognitive_memory.fault.repair` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 144 |

## 2. 职责

Safe, reversible-by-tombstone repairs for known Claim invariant breaks.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `repair_claim_invariant` | function | 13 | `def repair_claim_invariant(db: Database, claim_id: str, *, code: str) -> dict[str, Any]`  |
| `_repair_claim_invariant` | function | 32 | `def _repair_claim_invariant(db: Database, claim_id: str, *, code: str) -> dict[str, Any]` Apply the minimal governance-safe patch for a known invariant code. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.lifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycle`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.lifecycle](../claims/lifecycle.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.tracing.service](../tracing/service.md)

## 5. 被谁使用

- [cognitive_memory.fault.pipeline](pipeline.md)
- [cognitive_memory.fault.validation](validation.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/repair.py`](../../../../../service/src/cognitive_memory/fault/repair.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
