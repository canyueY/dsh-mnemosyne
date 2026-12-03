# unit.test_audit_regressions

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_audit_regressions.py`](../../../../service/tests/unit/test_audit_regressions.py) · 184 行 · hash `67f365b8ddfa`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_audit_regressions.md` |
| 源码路径 | `service/tests/unit/test_audit_regressions.py` |
| 模块 | `unit.test_audit_regressions` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 184 |

## 2. 职责

Acceptance cases from the three-note audit, using real scratch SQLite state.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ctx` | function | 20 | `def ctx()`  |
| `agent` | function | 27 | `def agent(client, banks=('personal',))`  |
| `test_cross_bank_write_and_inference_denied` | function | 45 | `def test_cross_bank_write_and_inference_denied(ctx, operation, payload)`  |
| `test_secondary_object_scope_and_actor` | function | 55 | `def test_secondary_object_scope_and_actor(ctx)`  |
| `test_missing_evidence_never_verified_or_partially_committed` | function | 65 | `def test_missing_evidence_never_verified_or_partially_committed(ctx)`  |
| `test_valid_evidence_verified_and_revocation_rechecks` | function | 74 | `def test_valid_evidence_verified_and_revocation_rechecks(ctx)`  |
| `test_counterevidence_cannot_be_overridden_by_boolean` | function | 88 | `def test_counterevidence_cannot_be_overridden_by_boolean(ctx)`  |
| `test_hidden_evidence_removes_all_verified_markers` | function | 96 | `def test_hidden_evidence_removes_all_verified_markers(ctx)`  |
| `test_trace_durable_and_trace_failure_rolls_back` | function | 105 | `def test_trace_durable_and_trace_failure_rolls_back(ctx)`  |
| `test_identity_preserves_argument_order_decimal_and_null` | function | 118 | `def test_identity_preserves_argument_order_decimal_and_null()`  |
| `test_preview_has_no_database_writes` | function | 127 | `def test_preview_has_no_database_writes(ctx)`  |
| `test_approved_payload_change_rejected` | function | 135 | `def test_approved_payload_change_rejected(ctx)`  |
| `test_wrong_version_and_concurrent_duplicate` | function | 144 | `def test_wrong_version_and_concurrent_duplicate(ctx)`  |
| `test_hidden_evidence_does_not_leak_through_decision_history` | function | 155 | `def test_hidden_evidence_does_not_leak_through_decision_history(ctx)`  |
| `test_grant_revoked_after_request_auth_is_rechecked_at_commit` | function | 172 | `def test_grant_revoked_after_request_auth_is_rechecked_at_commit(ctx)`  |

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
- `cognitive_memory.cognition.schema_ops`
- `cognitive_memory.cognition.schema_ops.assimilate_schema`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.access`
- `cognitive_memory.governance.access.AccessContext`
- `cognitive_memory.governance.access.recheck_write_access`
- `cognitive_memory.identity.grants`
- `cognitive_memory.identity.grants.revoke_grant`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.approve_batch`
- `cognitive_memory.migration.staging.commit_batch`
- `cognitive_memory.migration.staging.preview_batch`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `concurrent.futures`
- `concurrent.futures.ThreadPoolExecutor`
- `fastapi`
- `fastapi.HTTPException`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `pathlib`
- `pathlib.Path`
- `pytest`
- `tempfile`
- `tests.support`
- `tests.support.seed_evidence`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.ast](../../service/cognitive_memory/claims/ast.md)
- [cognitive_memory.claims.normalize](../../service/cognitive_memory/claims/normalize.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.schema_ops](../../service/cognitive_memory/cognition/schema_ops.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.governance.access](../../service/cognitive_memory/governance/access.md)
- [cognitive_memory.identity.grants](../../service/cognitive_memory/identity/grants.md)
- [cognitive_memory.migration.staging](../../service/cognitive_memory/migration/staging.md)
- [cognitive_memory.security.context](../../service/cognitive_memory/security/context.md)
- [cognitive_memory.tracing.service](../../service/cognitive_memory/tracing/service.md)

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

直接打开 [`service/tests/unit/test_audit_regressions.py`](../../../../service/tests/unit/test_audit_regressions.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
