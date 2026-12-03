# cognitive_memory.api.app

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/api/app.py`](../../../../../service/src/cognitive_memory/api/app.py) · 2454 行 · hash `d54216dcbbdf`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/api/app.md` |
| 源码路径 | `service/src/cognitive_memory/api/app.py` |
| 模块 | `cognitive_memory.api.app` |
| 分类 | `service/api` |
| 文档类型 | `service` |
| 行数 | 2454 |

## 2. 职责

FastAPI REST：统一前缀 /api/v1，全部委托 MemoryService。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `create_app` | function | 88 | `def create_app(service: MemoryService, *, access_token: str, api_prefix: str='/api/v1') -> FastAPI`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.answer_selection`
- `cognitive_memory.cognition.answer_selection.AnswerSelectionService`
- `cognitive_memory.cognition.change_detect`
- `cognitive_memory.cognition.change_detect.detect_changes_for_observation`
- `cognitive_memory.cognition.change_plan`
- `cognitive_memory.cognition.change_plan.apply_change_plan`
- `cognitive_memory.cognition.change_plan.build_plans_for_observation`
- `cognitive_memory.cognition.change_plan.rollback_change_plan`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.BACKGROUND_CONSOLIDATION_ENABLED`
- `cognitive_memory.cognition.consolidate.consolidate_session`
- `cognitive_memory.cognition.emotion_extract`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_for_observation`
- `cognitive_memory.cognition.emotion_patterns`
- `cognitive_memory.cognition.emotion_patterns.scan_emotion_behavior_patterns`
- `cognitive_memory.cognition.execution_receipts`
- `cognitive_memory.cognition.execution_receipts.ExecutionReceiptStore`
- `cognitive_memory.cognition.loop_models`
- `cognitive_memory.cognition.loop_models.CognitiveTask`
- `cognitive_memory.cognition.loop_models.LearningProposal`
- `cognitive_memory.cognition.loop_models.ProfileHypothesis`
- `cognitive_memory.cognition.loop_models.TaskFeedback`
- `cognitive_memory.cognition.loop_models.ValidationSuite`
- `cognitive_memory.cognition.loops`
- `cognitive_memory.cognition.loops.CognitiveLoops`
- `cognitive_memory.cognition.metacognition`
- `cognitive_memory.cognition.metacognition.analyze_impact`
- `cognitive_memory.cognition.metacognition.reflect`
- `cognitive_memory.cognition.persistence`
- `cognitive_memory.cognition.persistence.scan_persistence_patterns`
- `cognitive_memory.cognition.reevaluate`
- `cognitive_memory.cognition.reevaluate.run_reevaluation`
- `cognitive_memory.cognition.schema_discovery`
- `cognitive_memory.cognition.schema_discovery.discover_schema_candidates`
- `cognitive_memory.cognition.schema_network`
- `cognitive_memory.cognition.schema_network.impact_of_schema`
- `cognitive_memory.cognition.schema_network.merge_schemas`
- `cognitive_memory.cognition.schema_network.split_schema`
- `cognitive_memory.cognition.schema_ops`
- `cognitive_memory.cognition.schema_ops.accommodate_schema`
- `cognitive_memory.cognition.schema_ops.apply_cognitive_change_plan`
- `cognitive_memory.cognition.schema_ops.assimilate_schema`
- `cognitive_memory.cognition.session_checkpoint`
- `cognitive_memory.cognition.session_checkpoint.SessionLedger`
- `cognitive_memory.components.manager`
- `cognitive_memory.components.manager.ComponentManager`
- `cognitive_memory.components.profiles`
- `cognitive_memory.components.profiles.get_profile`
- `cognitive_memory.components.profiles.list_profiles`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.ConflictError`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.core.service.NotFoundError`
- `cognitive_memory.domain.entity`
- `cognitive_memory.domain.entity.list_entities`
- `cognitive_memory.domain.entity.upsert_entity`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.AbAssignIn`
- `cognitive_memory.domain.models.AbOutcomeIn`
- `cognitive_memory.domain.models.AbReportIn`
- `cognitive_memory.domain.models.AnswerSelectIn`
- `cognitive_memory.domain.models.AuthorityTransitionIn`
- `cognitive_memory.domain.models.CapabilityCheckIn`
- `cognitive_memory.domain.models.CapabilitySetIn`
- `cognitive_memory.domain.models.ChangeDetectIn`
- `cognitive_memory.domain.models.ChangePlanApplyIn`
- `cognitive_memory.domain.models.ChangePlanBuildIn`
- `cognitive_memory.domain.models.ClaimEvidenceIn`
- `cognitive_memory.domain.models.ClaimExpireIn`
- `cognitive_memory.domain.models.ClaimMergeIn`
- `cognitive_memory.domain.models.ClaimParseIn`
- `cognitive_memory.domain.models.ClaimProposeIn`
- `cognitive_memory.domain.models.ClaimRedirectIn`
- `cognitive_memory.domain.models.ClaimRelateIn`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.parser](../claims/parser.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.cognition.change_detect](../cognition/change_detect.md)
- [cognitive_memory.cognition.change_plan](../cognition/change_plan.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.cognition.emotion_patterns](../cognition/emotion_patterns.md)
- [cognitive_memory.cognition.execution_receipts](../cognition/execution_receipts.md)
- [cognitive_memory.cognition.loop_models](../cognition/loop_models.md)
- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.cognition.metacognition](../cognition/metacognition.md)
- [cognitive_memory.cognition.persistence](../cognition/persistence.md)
- [cognitive_memory.cognition.reevaluate](../cognition/reevaluate.md)
- [cognitive_memory.cognition.schema_discovery](../cognition/schema_discovery.md)
- [cognitive_memory.cognition.schema_network](../cognition/schema_network.md)
- [cognitive_memory.cognition.schema_ops](../cognition/schema_ops.md)
- [cognitive_memory.cognition.session_checkpoint](../cognition/session_checkpoint.md)
- [cognitive_memory.components.manager](../components/manager.md)
- [cognitive_memory.components.profiles](../components/profiles.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.entity](../domain/entity.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domains.registrar](../domains/registrar.md)
- [cognitive_memory.evidence](../evidence/__init__.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.fault.pipeline](../fault/pipeline.md)
- [cognitive_memory.governance.ab_experiment](../governance/ab_experiment.md)
- [cognitive_memory.governance.access](../governance/access.md)
- [cognitive_memory.governance.capability_gate](../governance/capability_gate.md)
- [cognitive_memory.governance.cutover](../governance/cutover.md)
- [cognitive_memory.governance.policy](../governance/policy.md)
- [cognitive_memory.governance.reinforcement_learning](../governance/reinforcement_learning.md)
- [cognitive_memory.governance.value_system](../governance/value_system.md)
- [cognitive_memory.governance.workspace](../governance/workspace.md)
- [cognitive_memory.identity](../identity/__init__.md)
- [cognitive_memory.ingestion](../ingestion/__init__.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.migration.compat_gateway](../migration/compat_gateway.md)
- [cognitive_memory.migration.export_interchange](../migration/export_interchange.md)
- [cognitive_memory.retrieval.pipeline](../retrieval/pipeline.md)
- [cognitive_memory.security.disclosure](../security/disclosure.md)
- [cognitive_memory.strategy.experience_store](../strategy/experience_store.md)
- [cognitive_memory.strategy.metacontroller](../strategy/metacontroller.md)
- [cognitive_memory.strategy.offline_eval](../strategy/offline_eval.md)
- [cognitive_memory.strategy.propensity](../strategy/propensity.md)
- [cognitive_memory.strategy.strategy_store](../strategy/strategy_store.md)
- [cognitive_memory.strategy.task_queue](../strategy/task_queue.md)
- [cognitive_memory.tracing.cost_ledger](../tracing/cost_ledger.md)
- [cognitive_memory.tracing.health_probes](../tracing/health_probes.md)

## 5. 被谁使用

- [cognitive_memory.bootstrap](../bootstrap.md)

## 6. 契约事实

### API / 工具入口

- `{pref}/health` → `health`（第 130 行）
- `/healthz` → `healthz`（第 135 行）
- `{pref}/cognition/health/probes` → `cognition_health_probes`（第 139 行）
- `{pref}/cognition/health/explain` → `cognition_health_explain`（第 156 行）
- `{pref}/memories/search` → `search`（第 170 行）
- `{pref}/shallow/policy` → `shallow_policy`（第 193 行）
- `{pref}/shallow/{{memory_id}}/select` → `shallow_select`（第 198 行）
- `{pref}/memories/{{memory_id}}` → `get_memory`（第 208 行）
- `{pref}/memories` → `propose`（第 220 行）
- `{pref}/memories/{{memory_id}}` → `update`（第 239 行）
- `{pref}/memories/{{memory_id}}` → `forget`（第 249 行）
- `{pref}/observations` → `observations`（第 281 行）
- `{pref}/identities` → `list_identities`（第 306 行）
- `{pref}/identities` → `upsert_identity`（第 317 行）
- `{pref}/identities/{{principal_id}}` → `get_identity`（第 324 行）
- `{pref}/agents/register` → `agents_register`（第 337 行）
- `{pref}/agents/{{agent_id}}/grants` → `agents_issue_grant`（第 348 行）
- `{pref}/agents/grants` → `agents_list_grants`（第 369 行）
- `{pref}/agents/{{agent_id}}/revoke` → `agents_revoke`（第 378 行）
- `{pref}/agents/check` → `agents_check`（第 387 行）
- `{pref}/agents/audit` → `agents_audit`（第 405 行）
- `{pref}/agents/act/search` → `agents_act_search`（第 416 行）
- `{pref}/evidence` → `evidence_attach`（第 452 行）
- `{pref}/evidences` → `evidences_create`（第 486 行）
- `{pref}/evidences/{{evidence_id}}` → `evidences_get`（第 521 行）
- `{pref}/evidences/{{evidence_id}}/assessment` → `evidence_assessment`（第 538 行）
- `{pref}/evidences/independence` → `evidences_independence`（第 551 行）
- `{pref}/memories/{{memory_id}}/evidence` → `evidence_list`（第 563 行）
- `{pref}/banks` → `banks`（第 568 行）
- `{pref}/authority` → `authority_get`（第 573 行）
- `{pref}/authority/transition` → `authority_transition`（第 577 行）
- `{pref}/authority/cutover/preview` → `authority_cutover_preview`（第 588 行）
- `{pref}/authority/cutover/execute` → `authority_cutover_execute`（第 594 行）
- `{pref}/adoption/export` → `adoption_export`（第 609 行）
- `{pref}/contract` → `contract`（第 640 行）
- `{pref}/feedback` → `feedback`（第 644 行）
- `{pref}/contexts/build` → `contexts`（第 648 行）
- `{pref}/retrieve` → `retrieve`（第 652 行）
- `{pref}/tasks` → `create_task`（第 674 行）
- `{pref}/tasks/{{task_id}}` → `get_task`（第 678 行）
- `{pref}/relations` → `create_relation`（第 683 行）
- `{pref}/memories/{{memory_id}}/relations` → `get_relations`（第 696 行）
- `{pref}/changes/detect` → `changes_detect`（第 701 行）
- `{pref}/changes/candidates` → `changes_candidates`（第 719 行）
- `{pref}/changes/plans` → `changes_plans_build`（第 739 行）
- `{pref}/changes/plans` → `changes_plans_list`（第 750 行）
- `{pref}/changes/plans/{{plan_id}}/apply` → `changes_plans_apply`（第 759 行）
- `{pref}/changes/plans/{{plan_id}}/rollback` → `changes_plans_rollback`（第 771 行）
- `{pref}/interests/trends` → `interests_trends`（第 777 行）
- `{pref}/reevaluate` → `reevaluate`（第 789 行）
- `{pref}/patterns/scan` → `patterns_scan`（第 800 行）
- `{pref}/emotion/extract` → `emotion_extract`（第 812 行）
- `{pref}/emotion/candidates` → `emotion_candidates`（第 824 行）
- `{pref}/emotion/patterns/scan` → `emotion_patterns_scan`（第 840 行）
- `{pref}/schemas/discover` → `schemas_discover`（第 871 行）
- `{pref}/compat/mem0/add` → `compat_add`（第 884 行）
- `{pref}/compat/mem0/search` → `compat_search`（第 895 行）
- `{pref}/compat/mem0/{{memory_id}}` → `compat_get`（第 905 行）
- `{pref}/compat/mem0/{{memory_id}}` → `compat_delete`（第 912 行）
- `{pref}/claims/parse` → `claims_parse`（第 938 行）
- `{pref}/claims/propose` → `claims_propose`（第 959 行）
- `{pref}/claims/{{claim_id}}` → `claims_get`（第 981 行）
- `{pref}/claims/{{claim_id}}/transition` → `claims_transition`（第 1015 行）
- `{pref}/claims/{{claim_id}}/as-of` → `claim_as_of`（第 1034 行）
- `{pref}/claims/{{claim_id}}/replay` → `claim_replay`（第 1044 行）
- `{pref}/claims/{{claim_id}}/supersede` → `claims_supersede`（第 1049 行）
- `{pref}/claims/{{claim_id}}/retract` → `claims_retract`（第 1067 行）
- `{pref}/claims/{{claim_id}}/expire` → `claims_expire`（第 1084 行）
- `{pref}/claims/{{claim_id}}/decisions` → `claims_decisions`（第 1100 行）
- `{pref}/claims/{{claim_id}}/evidence` → `claims_evidence`（第 1129 行）
- `{pref}/claims/{{claim_id}}/redirect` → `claims_redirect`（第 1146 行）
- `{pref}/claims/{{claim_id}}/merge` → `claims_merge`（第 1158 行）
- `{pref}/claims/{{claim_id}}/split` → `claims_split`（第 1175 行）
- `{pref}/claims/{{claim_id}}/relations` → `claims_relations`（第 1191 行）
- `{pref}/fault/pipeline` → `fault_pipeline`（第 1202 行）
- `{pref}/claims/{{claim_id}}/verify` → `claims_verify`（第 1248 行）
- `{pref}/claims/semantic-suggest` → `claims_semantic_suggest`（第 1266 行）
- `{pref}/tms/justifications` → `tms_add_justification`（第 1282 行）
- `{pref}/tms/propagate` → `tms_propagate`（第 1297 行）
- `{pref}/tms/belief/{{node_id}}` → `tms_belief`（第 1313 行）


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/api/app.py`](../../../../../service/src/cognitive_memory/api/app.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
