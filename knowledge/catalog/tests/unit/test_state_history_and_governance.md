# unit.test_state_history_and_governance

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_state_history_and_governance.py`](../../../../service/tests/unit/test_state_history_and_governance.py) · 115 行 · hash `06331faa47f0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_state_history_and_governance.md` |
| 源码路径 | `service/tests/unit/test_state_history_and_governance.py` |
| 模块 | `unit.test_state_history_and_governance` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 115 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ctx` | function | 17 | `def ctx(tmp_path)`  |
| `test_proposal_idempotency_and_stale_version_conflict` | function | 23 | `def test_proposal_idempotency_and_stale_version_conflict(ctx)`  |
| `test_split_preview_zero_writes_and_private_flag_no_bypass` | function | 40 | `def test_split_preview_zero_writes_and_private_flag_no_bypass(ctx)`  |
| `test_asof_and_deterministic_reexecution` | function | 50 | `def test_asof_and_deterministic_reexecution(ctx)`  |
| `test_legacy_identity_reused_without_hash_or_id_rewrite` | function | 61 | `def test_legacy_identity_reused_without_hash_or_id_rewrite(ctx)`  |
| `test_quantities_do_not_collapse_unit_case` | function | 72 | `def test_quantities_do_not_collapse_unit_case()`  |
| `test_revocation_concurrent_with_verification_never_leaves_verified` | function | 80 | `def test_revocation_concurrent_with_verification_never_leaves_verified(ctx)`  |
| `test_self_support_and_time_budget_are_explicit` | function | 93 | `def test_self_support_and_time_budget_are_explicit()`  |
| `test_schema_http_preview_does_not_persist` | function | 102 | `def test_schema_http_preview_does_not_persist(ctx)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.schema_network`
- `cognitive_memory.cognition.schema_network.split_schema`
- `cognitive_memory.cognition.schema_ops`
- `cognitive_memory.cognition.schema_ops.apply_cognitive_change_plan`
- `cognitive_memory.cognition.schema_ops.assimilate_schema`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.tms.engine`
- `cognitive_memory.tms.engine.TruthMaintenanceEngine`
- `concurrent.futures`
- `concurrent.futures.ThreadPoolExecutor`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `json`
- `pytest`
- `tests.support`
- `tests.support.seed_evidence`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.ast](../../service/cognitive_memory/claims/ast.md)
- [cognitive_memory.claims.normalize](../../service/cognitive_memory/claims/normalize.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.schema_network](../../service/cognitive_memory/cognition/schema_network.md)
- [cognitive_memory.cognition.schema_ops](../../service/cognitive_memory/cognition/schema_ops.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.tms.engine](../../service/cognitive_memory/tms/engine.md)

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

直接打开 [`service/tests/unit/test_state_history_and_governance.py`](../../../../service/tests/unit/test_state_history_and_governance.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
