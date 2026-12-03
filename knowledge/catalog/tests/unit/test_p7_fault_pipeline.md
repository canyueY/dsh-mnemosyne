# unit.test_p7_fault_pipeline

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p7_fault_pipeline.py`](../../../../service/tests/unit/test_p7_fault_pipeline.py) · 167 行 · hash `0c141fe0d792`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p7_fault_pipeline.md` |
| 源码路径 | `service/tests/unit/test_p7_fault_pipeline.py` |
| 模块 | `unit.test_p7_fault_pipeline` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 167 |

## 2. 职责

Task-book P7: invariant → earliest → diff → min repro → root → repair validation.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `P7FaultPipelineTests` | class | 22 | `class P7FaultPipelineTests`  |
| `P7FaultPipelineTests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `P7FaultPipelineTests.tearDown` | method | 29 | `def tearDown(self) -> None`  |
| `P7FaultPipelineTests._assert_full_stages` | method | 33 | `def _assert_full_stages(self, out: dict) -> None`  |
| `P7FaultPipelineTests.test_no_violation_short_circuits` | method | 52 | `def test_no_violation_short_circuits(self) -> None`  |
| `P7FaultPipelineTests.test_redirect_without_tombstone_localized_and_repaired` | method | 58 | `def test_redirect_without_tombstone_localized_and_repaired(self) -> None`  |
| `P7FaultPipelineTests.test_inject_verified_without_evidence_auto_repair` | method | 85 | `def test_inject_verified_without_evidence_auto_repair(self) -> None`  |
| `P7FaultPipelineTests.test_inject_silent_verified_on_proposed_auto_repair` | method | 101 | `def test_inject_silent_verified_on_proposed_auto_repair(self) -> None`  |
| `P7FaultPipelineTests.test_inject_lifecycle_mismatch_auto_repair` | method | 117 | `def test_inject_lifecycle_mismatch_auto_repair(self) -> None`  |
| `P7FaultPipelineTests.test_execute_rollback_drill` | method | 133 | `def test_execute_rollback_drill(self) -> None`  |
| `P7FaultPipelineTests.test_migration_015_tables` | method | 153 | `def test_migration_015_tables(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.fault.inject`
- `cognitive_memory.fault.inject.inject_redirect_without_tombstone`
- `cognitive_memory.fault.inject.inject_silent_verified_on_proposed`
- `cognitive_memory.fault.inject.inject_verified_status_lifecycle_mismatch`
- `cognitive_memory.fault.inject.inject_verified_without_evidence`
- `cognitive_memory.fault.invariants`
- `cognitive_memory.fault.invariants.check_claim_invariants`
- `cognitive_memory.fault.pipeline`
- `cognitive_memory.fault.pipeline.run_fault_pipeline`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.fault.inject](../../service/cognitive_memory/fault/inject.md)
- [cognitive_memory.fault.invariants](../../service/cognitive_memory/fault/invariants.md)
- [cognitive_memory.fault.pipeline](../../service/cognitive_memory/fault/pipeline.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)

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

直接打开 [`service/tests/unit/test_p7_fault_pipeline.py`](../../../../service/tests/unit/test_p7_fault_pipeline.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
