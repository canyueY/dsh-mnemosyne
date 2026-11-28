# unit.test_review_fixes_f0x

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_review_fixes_f0x.py`](../../../../service/tests/unit/test_review_fixes_f0x.py) · 301 行 · hash `1f10eba253ca`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_review_fixes_f0x.md` |
| 源码路径 | `service/tests/unit/test_review_fixes_f0x.py` |
| 模块 | `unit.test_review_fixes_f0x` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 301 |

## 2. 职责

Review-fixes F01–F03 / F08–F09 / F11 counterexample regressions.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ReviewFixesPythonTests` | class | 22 | `class ReviewFixesPythonTests`  |
| `ReviewFixesPythonTests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `ReviewFixesPythonTests.tearDown` | method | 31 | `def tearDown(self) -> None`  |
| `ReviewFixesPythonTests.test_fa03_target_arguments_must_match` | method | 35 | `def test_fa03_target_arguments_must_match(self) -> None`  |
| `ReviewFixesPythonTests.test_fa05_rejected_not_chosen` | method | 47 | `def test_fa05_rejected_not_chosen(self) -> None`  |
| `ReviewFixesPythonTests.test_fa02_cross_bank_checkpoint_denied` | method | 58 | `def test_fa02_cross_bank_checkpoint_denied(self) -> None`  |
| `ReviewFixesPythonTests.test_fa16_client_tokenizer_flag_ignored` | method | 104 | `def test_fa16_client_tokenizer_flag_ignored(self) -> None`  |
| `ReviewFixesPythonTests.test_c01_sourceless_claim_not_chosen_but_sourced_claim_is` | method | 113 | `def test_c01_sourceless_claim_not_chosen_but_sourced_claim_is(self) -> None`  |
| `ReviewFixesPythonTests._evidence` | method | 139 | `def _evidence(self, ref: str, content: str, *, provenance: str \| None=None, source_type: str='doc') -> str`  |
| `ReviewFixesPythonTests.test_b01_counterevidence_only_not_chosen_and_disclosed` | method | 149 | `def test_b01_counterevidence_only_not_chosen_and_disclosed(self) -> None`  |
| `ReviewFixesPythonTests.test_b01_unknown_provenance_evidence_is_not_support` | method | 163 | `def test_b01_unknown_provenance_evidence_is_not_support(self) -> None`  |
| `ReviewFixesPythonTests.test_b01_support_plus_counter_is_chosen_with_counter_reason` | method | 178 | `def test_b01_support_plus_counter_is_chosen_with_counter_reason(self) -> None`  |
| `ReviewFixesPythonTests.test_c03_nested_envelope_tokenizer_flags_ignored` | method | 193 | `def test_c03_nested_envelope_tokenizer_flags_ignored(self) -> None`  |
| `ReviewFixesPythonTests.test_c04_mixed_filtered_context_does_not_leak_expired_record` | method | 206 | `def test_c04_mixed_filtered_context_does_not_leak_expired_record(self) -> None`  |
| `ReviewFixesPythonTests.test_fa14_expired_not_restored_by_fusion_fallback` | method | 226 | `def test_fa14_expired_not_restored_by_fusion_fallback(self) -> None`  |
| `ReviewFixesPythonTests.test_fa21_checkpoint_resume_rejects_source_revision_drift` | method | 241 | `def test_fa21_checkpoint_resume_rejects_source_revision_drift(self) -> None`  |
| `ReviewFixesPythonTests.test_fa20_dispatcher_lease_rejects_stale_worker` | method | 284 | `def test_fa20_dispatcher_lease_rejects_stale_worker(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.session_checkpoint`
- `cognitive_memory.cognition.session_checkpoint.SessionLedger`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.jobs.dispatcher`
- `cognitive_memory.jobs.dispatcher.BackgroundRuntime`
- `cognitive_memory.retrieval.pipeline`
- `cognitive_memory.retrieval.pipeline.run_retrieve`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.FencingError`
- `cognitive_memory.strategy.fencing.WorkerLeaseManager`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `json`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.session_checkpoint](../../service/cognitive_memory/cognition/session_checkpoint.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.jobs.dispatcher](../../service/cognitive_memory/jobs/dispatcher.md)
- [cognitive_memory.retrieval.pipeline](../../service/cognitive_memory/retrieval/pipeline.md)
- [cognitive_memory.strategy.fencing](../../service/cognitive_memory/strategy/fencing.md)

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

直接打开 [`service/tests/unit/test_review_fixes_f0x.py`](../../../../service/tests/unit/test_review_fixes_f0x.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
