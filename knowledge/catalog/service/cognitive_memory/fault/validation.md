# cognitive_memory.fault.validation

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/validation.py`](../../../../../service/src/cognitive_memory/fault/validation.py) · 73 行 · hash `7cf406ecaba7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/validation.md` |
| 源码路径 | `service/src/cognitive_memory/fault/validation.py` |
| 模块 | `cognitive_memory.fault.validation` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 73 |

## 2. 职责

Execute reproduction, repair replay and regression against isolated databases.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `snapshot_database` | function | 12 | `def snapshot_database(db)`  |
| `clone_snapshot` | function | 20 | `def clone_snapshot(snapshot)`  |
| `reproduce` | function | 31 | `def reproduce(snapshot, claim_id, code)`  |
| `replay_repair` | function | 40 | `def replay_repair(snapshot, claim_id, code, expected)`  |
| `regression_suite` | function | 51 | `def regression_suite()`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.fault.inject`
- `cognitive_memory.fault.inject.INJECTORS`
- `cognitive_memory.fault.invariants`
- `cognitive_memory.fault.invariants.check_claim_invariants`
- `cognitive_memory.fault.repair`
- `cognitive_memory.fault.repair.repair_claim_invariant`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `contextlib`
- `contextlib.contextmanager`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.fault.inject](inject.md)
- [cognitive_memory.fault.invariants](invariants.md)
- [cognitive_memory.fault.repair](repair.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.fault.pipeline](pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [support](../../../tests/support.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_p9_claim_dry_run](../../../tests/unit/test_p9_claim_dry_run.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/validation.py`](../../../../../service/src/cognitive_memory/fault/validation.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
