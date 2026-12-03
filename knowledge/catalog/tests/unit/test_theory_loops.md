# unit.test_theory_loops

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_theory_loops.py`](../../../../service/tests/unit/test_theory_loops.py) · 446 行 · hash `653cb3be5e30`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_theory_loops.md` |
| 源码路径 | `service/tests/unit/test_theory_loops.py` |
| 模块 | `unit.test_theory_loops` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 446 |

## 2. 职责

Behavioral acceptance of the reconstructed theory, on isolated real Banks.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `env` | function | 26 | `def env(tmp_path)`  |
| `verified` | function | 32 | `def verified(ctx, text='我喜欢咖啡', *, scope=None, root='root-coffee', bank='personal')`  |
| `task` | function | 42 | `def task(cid, **kwargs)`  |
| `test_feedback_is_not_fact_evidence` | function | 54 | `def test_feedback_is_not_fact_evidence(env, source, extra)`  |
| `test_feedback_kind_persisted_without_false_attribution` | function | 63 | `def test_feedback_kind_persisted_without_false_attribution(env)`  |
| `test_metadata_and_repetition_cannot_promote_hypothesis` | function | 72 | `def test_metadata_and_repetition_cannot_promote_hypothesis(env)`  |
| `test_negation_and_temporal_context_are_not_collapsed` | function | 80 | `def test_negation_and_temporal_context_are_not_collapsed()`  |
| `test_validity_intervals_do_not_deduplicate_distinct_claims` | function | 85 | `def test_validity_intervals_do_not_deduplicate_distinct_claims(env)`  |
| `test_qualifiers_are_preserved_as_unknown_instead_of_generalized` | function | 94 | `def test_qualifiers_are_preserved_as_unknown_instead_of_generalized(text)`  |
| `test_different_importers_do_not_create_independent_roots` | function | 100 | `def test_different_importers_do_not_create_independent_roots(env)`  |
| `test_transitive_and_cyclic_provenance` | function | 108 | `def test_transitive_and_cyclic_provenance(env)`  |
| `test_generated_content_cannot_verify_itself` | function | 121 | `def test_generated_content_cannot_verify_itself(env, kind)`  |
| `test_task_selection_is_not_execution_success` | function | 131 | `def test_task_selection_is_not_execution_success(env)`  |
| `test_context_missing_bank_scope_and_action_authorization` | function | 141 | `def test_context_missing_bank_scope_and_action_authorization(env)`  |
| `test_budget_does_not_silently_drop_low_rank_counter_candidate` | function | 150 | `def test_budget_does_not_silently_drop_low_rank_counter_candidate(env)`  |
| `test_cache_reuse_and_revocation_invalidation` | function | 160 | `def test_cache_reuse_and_revocation_invalidation(env)`  |
| `test_cache_rechecks_time_even_without_version_change` | function | 170 | `def test_cache_rechecks_time_even_without_version_change(env, monkeypatch)`  |
| `learning` | function | 179 | `def learning(env, *, bad=False)`  |
| `unlock` | function | 196 | `def unlock(ctx)`  |
| `test_preregistered_learning_apply_and_versioned_rollback` | function | 200 | `def test_preregistered_learning_apply_and_versioned_rollback(env)`  |
| `test_bad_update_cannot_publish_even_if_report_is_tampered` | function | 219 | `def test_bad_update_cannot_publish_even_if_report_is_tampered(env)`  |
| `test_stale_validation_cannot_publish` | function | 234 | `def test_stale_validation_cannot_publish(env, change)`  |
| `test_training_overlap_and_unknown_rule_fields_are_rejected` | function | 246 | `def test_training_overlap_and_unknown_rule_fields_are_rejected(env)`  |
| `test_rollback_cannot_clobber_later_schema_update` | function | 257 | `def test_rollback_cannot_clobber_later_schema_update(env)`  |
| `test_profile_remains_contextual_hypothesis` | function | 268 | `def test_profile_remains_contextual_hypothesis(env, kind)`  |
| `test_rest_routes_validate_and_require_node_token` | function | 280 | `def test_rest_routes_validate_and_require_node_token(env)`  |
| `test_named_subject_negation_and_location_are_preserved` | function | 293 | `def test_named_subject_negation_and_location_are_preserved()`  |
| `test_atomic_publication_rolls_back_schema_and_receipt_on_failure` | function | 303 | `def test_atomic_publication_rolls_back_schema_and_receipt_on_failure(env, monkeypatch)`  |
| `test_evidence_retraction_revisits_descendants_but_preserves_independent_support` | function | 320 | `def test_evidence_retraction_revisits_descendants_but_preserves_independent_support(env)`  |
| `test_grounded_claim_promotion_has_positive_path` | function | 340 | `def test_grounded_claim_promotion_has_positive_path(env)`  |
| `test_result_records_cause_hypotheses_without_claiming_diagnosis` | function | 352 | `def test_result_records_cause_hypotheses_without_claiming_diagnosis(env)`  |
| `test_python_sdk_reaches_actual_cognitive_routes` | function | 365 | `def test_python_sdk_reaches_actual_cognitive_routes(env)`  |
| `test_counterevidence_blocks_rule_and_cache` | function | 375 | `def test_counterevidence_blocks_rule_and_cache(env)`  |
| `test_cache_and_full_path_agree_without_mutating_claims` | function | 389 | `def test_cache_and_full_path_agree_without_mutating_claims(env)`  |
| `test_migration_preserves_old_bank_and_marks_historical_parser` | function | 401 | `def test_migration_preserves_old_bank_and_marks_historical_parser(tmp_path, monkeypatch)`  |
| `test_api_learning_roundtrip_with_fixed_suite` | function | 424 | `def test_api_learning_roundtrip_with_fixed_suite(env)`  |
| `test_context_injection_labels_hypotheses_and_honors_budget` | function | 437 | `def test_context_injection_labels_hypotheses_and_honors_budget(env)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.feedback_learning`
- `cognitive_memory.cognition.feedback_learning.apply_feedback_learning`
- `cognitive_memory.cognition.loop_models`
- `cognitive_memory.cognition.loop_models.CognitiveTask`
- `cognitive_memory.cognition.loop_models.ExecutableRule`
- `cognitive_memory.cognition.loop_models.LearningProposal`
- `cognitive_memory.cognition.loop_models.ProfileHypothesis`
- `cognitive_memory.cognition.loop_models.TaskFeedback`
- `cognitive_memory.cognition.loop_models.ValidationSuite`
- `cognitive_memory.cognition.loops`
- `cognitive_memory.cognition.loops.CognitiveLoops`
- `cognitive_memory.cognition.promote`
- `cognitive_memory.cognition.promote.maybe_promote`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.FeedbackIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.sdk.client`
- `cognitive_memory.sdk.client.MnemosyneClient`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.migrations`
- `copy`
- `copy.deepcopy`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `json`
- `pydantic`
- `pydantic.ValidationError`
- `pytest`
- `tests.support`
- `tests.support.seed_evidence`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.normalize](../../service/cognitive_memory/claims/normalize.md)
- [cognitive_memory.claims.parser](../../service/cognitive_memory/claims/parser.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.feedback_learning](../../service/cognitive_memory/cognition/feedback_learning.md)
- [cognitive_memory.cognition.loop_models](../../service/cognitive_memory/cognition/loop_models.md)
- [cognitive_memory.cognition.loops](../../service/cognitive_memory/cognition/loops.md)
- [cognitive_memory.cognition.promote](../../service/cognitive_memory/cognition/promote.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.sdk.client](../../service/cognitive_memory/sdk/client.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.storage.migrations](../../service/cognitive_memory/storage/migrations.md)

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

直接打开 [`service/tests/unit/test_theory_loops.py`](../../../../service/tests/unit/test_theory_loops.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
