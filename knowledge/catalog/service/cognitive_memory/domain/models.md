# cognitive_memory.domain.models

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domain/models.py`](../../../../../service/src/cognitive_memory/domain/models.py) · 663 行 · hash `1eb6786babcb`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domain/models.md` |
| 源码路径 | `service/src/cognitive_memory/domain/models.py` |
| 模块 | `cognitive_memory.domain.models` |
| 分类 | `service/domain` |
| 文档类型 | `service` |
| 行数 | 663 |

## 2. 职责

领域模型与枚举（与 SQLite / API 契约对齐）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MemoryType` | class | 12 | `class MemoryType`  |
| `MemoryStatus` | class | 19 | `class MemoryStatus`  |
| `SourceKind` | class | 26 | `class SourceKind`  |
| `RelationKind` | class | 35 | `class RelationKind`  |
| `MemoryRelationIn` | class | 61 | `class MemoryRelationIn`  |
| `ChangeDetectIn` | class | 72 | `class ChangeDetectIn`  |
| `ChangePlanBuildIn` | class | 78 | `class ChangePlanBuildIn`  |
| `ChangePlanApplyIn` | class | 84 | `class ChangePlanApplyIn`  |
| `ReevaluateIn` | class | 88 | `class ReevaluateIn`  |
| `PatternScanIn` | class | 94 | `class PatternScanIn`  |
| `EmotionExtractIn` | class | 100 | `class EmotionExtractIn`  |
| `EmotionPatternScanIn` | class | 107 | `class EmotionPatternScanIn`  |
| `ObservationIn` | class | 114 | `class ObservationIn`  |
| `Observation` | class | 129 | `class Observation`  |
| `MemoryProposeIn` | class | 134 | `class MemoryProposeIn`  |
| `MemoryUpdateIn` | class | 146 | `class MemoryUpdateIn`  |
| `Memory` | class | 155 | `class Memory`  |
| `EvidenceLink` | class | 171 | `class EvidenceLink`  |
| `AuthorityTransitionIn` | class | 183 | `class AuthorityTransitionIn`  |
| `FeedbackIn` | class | 190 | `class FeedbackIn`  |
| `SearchQuery` | class | 199 | `class SearchQuery`  |
| `ContextBuildIn` | class | 220 | `class ContextBuildIn`  |
| `ContextBuildOut` | class | 235 | `class ContextBuildOut`  |
| `RetrieveIn` | class | 247 | `class RetrieveIn`  |
| `TaskCreateIn` | class | 267 | `class TaskCreateIn`  |
| `Task` | class | 273 | `class Task`  |
| `SchemaDiscoverIn` | class | 287 | `class SchemaDiscoverIn`  |
| `ClaimProposeIn` | class | 294 | `class ClaimProposeIn`  |
| `ClaimTransitionIn` | class | 303 | `class ClaimTransitionIn`  |
| `ClaimSupersedeIn` | class | 313 | `class ClaimSupersedeIn`  |
| `ClaimRetractIn` | class | 321 | `class ClaimRetractIn`  |
| `ClaimExpireIn` | class | 328 | `class ClaimExpireIn`  |
| `ClaimEvidenceIn` | class | 335 | `class ClaimEvidenceIn`  |
| `ClaimRedirectIn` | class | 341 | `class ClaimRedirectIn`  |
| `ClaimMergeIn` | class | 346 | `class ClaimMergeIn`  |
| `ClaimSplitIn` | class | 352 | `class ClaimSplitIn`  |
| `ClaimRelateIn` | class | 358 | `class ClaimRelateIn`  |
| `ClaimParseIn` | class | 362 | `class ClaimParseIn`  |
| `FaultPipelineIn` | class | 366 | `class FaultPipelineIn`  |
| `ClaimVerifyIn` | class | 372 | `class ClaimVerifyIn`  |
| `EvidenceObjectCreateIn` | class | 379 | `class EvidenceObjectCreateIn`  |
| `AnswerSelectIn` | class | 394 | `class AnswerSelectIn` E03：当前/历史答案选择（读路径，不写 verified）。 |
| `SessionMessageIn` | class | 408 | `class SessionMessageIn` E06：会话消息账本（稳定键去重；曝光≠事实支持）。 |
| `SessionDeliveryIn` | class | 420 | `class SessionDeliveryIn` E06：交付账本（交付≠理解）。 |
| `SessionCheckpointIn` | class | 429 | `class SessionCheckpointIn` E06：ContextManifest / 任务 checkpoint。 |
| `SessionResumeIn` | class | 447 | `class SessionResumeIn` E06：恢复前重新鉴权；未知副作用禁止盲重试。 |
| `UsageReceiptIn` | class | 454 | `class UsageReceiptIn` E07：调用级 usage 回执（预留/实测分开；同 attempt 去重）。 |
| `UsageReportIn` | class | 470 | `class UsageReportIn`  |
| `SessionConsolidateIn` | class | 474 | `class SessionConsolidateIn` E10：会话巩固（规则摘要；后台默认关闭至 E11）。 |
| `ExecutionPlanIn` | class | 484 | `class ExecutionPlanIn`  |
| `ExecutionObserveIn` | class | 494 | `class ExecutionObserveIn`  |
| `EvidenceIndependenceIn` | class | 499 | `class EvidenceIndependenceIn`  |
| `TmsJustificationIn` | class | 503 | `class TmsJustificationIn`  |
| `TmsPropagateIn` | class | 511 | `class TmsPropagateIn`  |
| `ExperienceCreateIn` | class | 517 | `class ExperienceCreateIn`  |
| `StrategyProposeIn` | class | 528 | `class StrategyProposeIn`  |
| `StrategyLogIn` | class | 535 | `class StrategyLogIn`  |
| `StrategyOfflineEvalIn` | class | 544 | `class StrategyOfflineEvalIn`  |
| `StrategyPropensityIn` | class | 550 | `class StrategyPropensityIn`  |
| `MetaControllerIn` | class | 556 | `class MetaControllerIn`  |
| `AbAssignIn` | class | 562 | `class AbAssignIn`  |
| `AbOutcomeIn` | class | 568 | `class AbOutcomeIn`  |
| `AbReportIn` | class | 575 | `class AbReportIn`  |
| `KnowledgeProposeIn` | class | 580 | `class KnowledgeProposeIn`  |
| `KnowledgeStatusIn` | class | 593 | `class KnowledgeStatusIn`  |
| `KnowledgeFromSchemaIn` | class | 597 | `class KnowledgeFromSchemaIn`  |
| `ValueAdaptIn` | class | 604 | `class ValueAdaptIn`  |
| `SchemaAssimilateIn` | class | 609 | `class SchemaAssimilateIn`  |
| `SchemaAccommodateIn` | class | 617 | `class SchemaAccommodateIn`  |
| `CognitiveChangePlanIn` | class | 625 | `class CognitiveChangePlanIn`  |
| `CognitiveChangePlanApplyIn` | class | 635 | `class CognitiveChangePlanApplyIn`  |
| `CapabilityCheckIn` | class | 640 | `class CapabilityCheckIn`  |
| `CapabilitySetIn` | class | 644 | `class CapabilitySetIn` 仅外部治理；Agent 不得调用。 |
| `ReflectionIn` | class | 653 | `class ReflectionIn`  |
| `ValueAnalyzeIn` | class | 659 | `class ValueAnalyzeIn`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `enum`
- `enum.Enum`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `typing`
- `typing.Any`
- `typing.Literal`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [mnemosyne_backup_restore_drill](../../../service-scripts/mnemosyne_backup_restore_drill.md)
- [mnemosyne_clean_install_e62](../../../service-scripts/mnemosyne_clean_install_e62.md)
- [mnemosyne_production_backup_signoff](../../../service-scripts/mnemosyne_production_backup_signoff.md)
- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.change_detect](../cognition/change_detect.md)
- [cognitive_memory.cognition.change_plan](../cognition/change_plan.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.cognition.feedback_learning](../cognition/feedback_learning.md)
- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.cognition.reevaluate](../cognition/reevaluate.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.ingestion.normalize](../ingestion/normalize.md)
- [cognitive_memory.ingestion.pipeline](../ingestion/pipeline.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive_memory.mcp.server](../mcp/server.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.migration.compat_gateway](../migration/compat_gateway.md)
- [cognitive_memory.migration.export_interchange](../migration/export_interchange.md)
- [cognitive_memory.migration.sink](../migration/sink.md)
- [cognitive_memory.migration.text_book_import](../migration/text_book_import.md)
- [cognitive_memory.onboarding](../onboarding.md)
- [cognitive_memory.retrieval.pipeline](../retrieval/pipeline.md)
- [cognitive_memory.retrieval.scoring](../retrieval/scoring.md)
- [cognitive_memory.tracing.health_probes](../tracing/health_probes.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_feedback_promote_loop](../../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_feedback_promote_loop](../../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domain/models.py`](../../../../../service/src/cognitive_memory/domain/models.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
