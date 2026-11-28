# cognitive_memory.claims.store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/store.py`](../../../../../service/src/cognitive_memory/claims/store.py) · 1264 行 · hash `2cfb49411621`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/store.md` |
| 源码路径 | `service/src/cognitive_memory/claims/store.py` |
| 模块 | `cognitive_memory.claims.store` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 1264 |

## 2. 职责

P2 Claim persistence — first-class rows (not Memory projections).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 27 | `def _now() -> str`  |
| `_new_id` | function | 31 | `def _new_id(prefix: str='clm') -> str`  |
| `_RejectedMutation` | class | 35 | `class _RejectedMutation`  |
| `_RejectedMutation.__init__` | method | 36 | `def __init__(self, result)`  |
| `atomic_mutation` | function | 40 | `def atomic_mutation(fn)` Serialize read/check/write; a rejected operation cannot partially commit. |
| `ClaimStore` | class | 55 | `class ClaimStore`  |
| `ClaimStore.__init__` | method | 56 | `def __init__(self, db: Database) -> None`  |
| `ClaimStore._record_trace` | method | 65 | `def _record_trace(self, judgment_type: str, *, input_refs: list[str] \| None=None, output_refs: list[str] \| None=None, evidence_refs: list[str] \| None=None, reason_codes: list[str] \| None=None, governance_critical: bool=False) -> str \| None`  |
| `ClaimStore._record_decision` | method | 87 | `def _record_decision(self, *, claim_id: str, operation: str, previous_status: str, next_status: str, reason: str, actor: str, evidence_refs: list[str] \| None, replacement_claim_id: str \| None, trace_id: str \| None, confidence: float \| None=None, decision_at: str \| None=None) -> str`  |
| `ClaimStore.propose_from_text` | method | 133 | `def propose_from_text(self, text: str, *, bank_id: str='personal', source_memory_id: str \| None=None, scope: dict[str, Any] \| None=None, persist_unresolved: bool=True, validity_from: str \| None=None, validity_to: str \| None=None) -> dict[str, Any]` Parse → normalize → persist Claim (lifecycle=proposed). Never verified. |
| `ClaimStore.get` | method | 277 | `def get(self, claim_id: str, *, follow_redirect: bool=True, principal: SecurityContext \| None=None, evidence_visible: bool=True, _visited: frozenset[str]=frozenset()) -> dict[str, Any] \| None`  |
| `ClaimStore._apply_visibility` | method | 354 | `def _apply_visibility(pack: dict[str, Any], visible_fields: list[str], denied_fields: list[str]) -> dict[str, Any]`  |
| `ClaimStore.find_by_hash` | method | 380 | `def find_by_hash(self, normalized_hash_value: str, *, bank_id: str) -> dict[str, Any] \| None`  |
| `ClaimStore.attach_evidence` | method | 405 | `def attach_evidence(self, claim_id: str, evidence_ref: str, *, role: str='support', independent: bool=False, materialize_evidence_object: bool=True, bank_id: str \| None=None) -> dict[str, Any]`  |
| `ClaimStore.list_evidence` | method | 475 | `def list_evidence(self, claim_id: str) -> list[dict[str, Any]]`  |
| `ClaimStore.transition` | method | 494 | `def transition(self, claim_id: str, target_status: str \| ClaimLifecycle, *, reason: str, evidence_refs: list[str] \| None=None, actor: str='', replacement_claim_id: str \| None=None, confidence: float \| None=None, decision_at: str \| None=None, expected_version: int \| None=None) -> dict[str, Any]`  |
| `ClaimStore.supersede` | method | 667 | `def supersede(self, claim_id: str, replacement_claim_id: str, *, reason: str='', evidence_refs: list[str] \| None=None, actor: str='', confidence: float \| None=None) -> dict[str, Any]`  |
| `ClaimStore.retract` | method | 687 | `def retract(self, claim_id: str, *, reason: str, evidence_refs: list[str] \| None=None, actor: str='', confidence: float \| None=None) -> dict[str, Any]`  |
| `ClaimStore.expire` | method | 698 | `def expire(self, claim_id: str, *, reason: str, evidence_refs: list[str] \| None=None, actor: str='', confidence: float \| None=None) -> dict[str, Any]`  |
| `ClaimStore.list_decisions` | method | 709 | `def list_decisions(self, claim_id: str, *, limit: int=50) -> list[dict[str, Any]]`  |
| `ClaimStore.submit_verified` | method | 743 | `def submit_verified(self, claim_id: str, *, evidence_refs: list[str], actor: str, authorized: bool=True, evidence_still_valid: bool=True, principal: SecurityContext \| None=None, expected_version: int \| None=None) -> dict[str, Any]` Sole path to Verified: engine re-check + persist record + lifecycle. |
| `ClaimStore.redirect` | method | 891 | `def redirect(self, source_id: str, target_id: str, *, reason: str='merge') -> dict[str, Any]`  |
| `ClaimStore.merge` | method | 985 | `def merge(self, source_id: str, target_id: str, *, reason: str='claim_merge', move_evidence: bool=True) -> dict[str, Any]` Merge source into target: redirect + optional evidence reassignment. |
| `ClaimStore.split` | method | 1046 | `def split(self, claim_id: str, parts: list[str], *, reason: str='claim_split', bank_id: str \| None=None) -> dict[str, Any]` Split one Claim into ≥2 new Claims; original is redirected to the first part. |
| `ClaimStore.relate` | method | 1103 | `def relate(self, claim_id_a: str, claim_id_b: str) -> dict[str, Any]` Evaluate typed relation between two persisted Claims. |
| `ClaimStore.as_of` | method | 1132 | `def as_of(self, claim_id: str, timestamp: str, *, principal=None)` Reconstruct recorded lifecycle at a time; never infer historical evidence validity. |
| `ClaimStore.replay` | method | 1162 | `def replay(self, claim_id: str)` Rerun the deterministic parser/normalizer and compare to the immutable AST. |
| `ClaimStore.semantic_suggest` | method | 1182 | `def semantic_suggest(self, query: str, *, bank_id: str='personal', limit: int=5, min_score: float=0.35) -> dict[str, Any]` Assistive Claim recall by surface similarity — never Verified. |
| `ClaimStore._row_to_dict` | method | 1230 | `def _row_to_dict(self, row: Any) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.lifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycleEngine`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.NORMALIZATION_VERSION`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.PARSER_VERSION`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.judgment.relations`
- `cognitive_memory.judgment.relations.evaluate_relation`
- `cognitive_memory.retrieval.semantic_sidepath`
- `cognitive_memory.retrieval.semantic_sidepath.pool_suggest`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tms.store`
- `cognitive_memory.tms.store.TmsStore`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `cognitive_memory.verification.assessment`
- `cognitive_memory.verification.assessment.POLICY_VERSION`
- `cognitive_memory.verification.assessment.assess_evidence`
- `cognitive_memory.verification.engine`
- `cognitive_memory.verification.engine.VerificationEngine`
- `cognitive_memory.verification.models`
- `cognitive_memory.verification.models.VerificationRecord`
- `cognitive_memory.verification.models.VerificationStatus`
- `cognitive_memory.verification.persist`
- `cognitive_memory.verification.persist.PersistentVerificationStore`
- `cognitive_memory.visibility.models`
- `cognitive_memory.visibility.models.VisibilityDecision`
- `cognitive_memory.visibility.service`
- `cognitive_memory.visibility.service.evaluate_visibility`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `functools`
- `functools.wraps`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](ast.md)
- [cognitive_memory.claims.lifecycle](lifecycle.md)
- [cognitive_memory.claims.normalize](normalize.md)
- [cognitive_memory.claims.parser](parser.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.judgment.relations](../judgment/relations.md)
- [cognitive_memory.retrieval.semantic_sidepath](../retrieval/semantic_sidepath.md)
- [cognitive_memory.security.context](../security/context.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.tms.store](../tms/store.md)
- [cognitive_memory.tracing.service](../tracing/service.md)
- [cognitive_memory.verification.assessment](../verification/assessment.md)
- [cognitive_memory.verification.engine](../verification/engine.md)
- [cognitive_memory.verification.models](../verification/models.md)
- [cognitive_memory.verification.persist](../verification/persist.md)
- [cognitive_memory.visibility.models](../visibility/models.md)
- [cognitive_memory.visibility.service](../visibility/service.md)

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.claims](__init__.md)
- [cognitive_memory.claims.shadow_replay](shadow_replay.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.fault.pipeline](../fault/pipeline.md)
- [cognitive_memory.fault.repair](../fault/repair.md)
- [cognitive_memory.fault.validation](../fault/validation.md)
- [cognitive_memory.migration.claim_trial](../migration/claim_trial.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [support](../../../tests/support.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_execution_receipts](../../../tests/unit/test_execution_receipts.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_node_config](../../../tests/unit/test_node_config.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/store.py`](../../../../../service/src/cognitive_memory/claims/store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
