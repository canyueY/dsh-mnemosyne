# cognitive_memory.core.service

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/core/service.py`](../../../../../service/src/cognitive_memory/core/service.py) · 2088 行 · hash `3a46e03d0ad7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/core/service.md` |
| 源码路径 | `service/src/cognitive_memory/core/service.py` |
| 模块 | `cognitive_memory.core.service` |
| 分类 | `service/core` |
| 文档类型 | `service` |
| 行数 | 2088 |

## 2. 职责

MemoryService — 唯一业务核心（MCP / REST 共用）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 37 | `def _now() -> str`  |
| `_loads` | function | 41 | `def _loads(s: str \| None, default: Any) -> Any`  |
| `_CJK_RE` | constant | 50 | `_CJK_RE = re.compile('[\\u4e00-\\u9fff]')`  |
| `_QUERY_SPLIT_RE` | constant | 51 | `_QUERY_SPLIT_RE = re.compile('[\\s,，。.!！?？;；:：/\\\\\|]+')`  |
| `_query_terms` | function | 54 | `def _query_terms(query: str, *, max_terms: int=12) -> list[str]` Chinese has no spaces; derive 2-char shingles for LIKE fallback. |
| `ConflictError` | class | 79 | `class ConflictError`  |
| `ConflictError.__init__` | method | 80 | `def __init__(self, message: str, *, code: str='conflict')`  |
| `NotFoundError` | class | 85 | `class NotFoundError`  |
| `NotFoundError.__init__` | method | 86 | `def __init__(self, message: str)`  |
| `MemoryService` | class | 91 | `class MemoryService`  |
| `MemoryService.__init__` | method | 92 | `def __init__(self, db: Database, bus: EventBus \| None=None, *, context_token_budget: int=1200, spatiotemporal_enable: bool=True, emotion_enable: bool=False, emotion_write_enabled: bool=False, emotion_shadow_only: bool=True, emotion_retrieval_enabled: bool=False)`  |
| `MemoryService._row_memory` | method | 122 | `def _row_memory(self, row: sqlite3.Row) -> Memory`  |
| `MemoryService._idempotent_get` | method | 146 | `def _idempotent_get(self, conn: sqlite3.Connection, key: str \| None, scope: str) -> Any \| None`  |
| `MemoryService._idempotent_put` | method | 157 | `def _idempotent_put(self, conn: sqlite3.Connection, key: str \| None, scope: str, response: Any) -> None`  |
| `MemoryService._emit` | method | 170 | `def _emit(self, conn: sqlite3.Connection, event_type: str, payload: dict[str, Any], *, producer: str='cognitive-memory', correlation_id: str \| None=None, causation_id: str \| None=None) -> str`  |
| `MemoryService._snapshot_version` | method | 221 | `def _snapshot_version(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService._fts_upsert` | method | 230 | `def _fts_upsert(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService.capture_observation` | method | 241 | `def capture_observation(self, body: ObservationIn) -> Observation`  |
| `MemoryService._insert_memory` | method | 382 | `def _insert_memory(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService.propose_memory` | method | 426 | `def propose_memory(self, body: MemoryProposeIn, *, write_guard: Callable[[], None] \| None=None) -> Memory`  |
| `MemoryService.get_memory` | method | 512 | `def get_memory(self, memory_id: str, *, include_evidence: bool=False) -> dict[str, Any]`  |
| `MemoryService.attach_evidence` | method | 533 | `def attach_evidence(self, body: Any) -> dict[str, Any]`  |
| `MemoryService.list_evidence` | method | 544 | `def list_evidence(self, memory_id: str) -> list[dict[str, Any]]`  |
| `MemoryService.list_banks` | method | 549 | `def list_banks(self) -> list[dict[str, Any]]`  |
| `MemoryService.get_authority` | method | 554 | `def get_authority(self) -> dict[str, Any]`  |
| `MemoryService.transition_authority` | method | 559 | `def transition_authority(self, state: str, *, reason: str='', allow_dual: bool=False, actor: str='api') -> dict[str, Any]`  |
| `MemoryService.update_memory` | method | 585 | `def update_memory(self, memory_id: str, body: MemoryUpdateIn) -> Memory`  |
| `MemoryService.forget_memory` | method | 639 | `def forget_memory(self, memory_id: str, *, hard: bool=False) -> dict[str, Any]` 软删除默认：invalidated；hard=True 时清理主表+FTS+证据（版本保留审计）。 P4 R17：级联 Claim/Evidence tombstone + TMS invalidate（Claim 行保留）。 E02：登记 source_revision_tombstone，阻止重复导入复活。 |
| `MemoryService.search` | method | 739 | `def search(self, q: SearchQuery) -> list[Memory]`  |
| `MemoryService._rerank_spatiotemporal` | method | 867 | `def _rerank_spatiotemporal(self, memories: list[Memory], *, mode: str='current', enable: bool=True, limit: int \| None=None) -> list[Memory]`  |
| `MemoryService._query_emotion_pack` | method | 892 | `def _query_emotion_pack(self, query: str) -> dict[str, Any]` 从查询文本抽情绪信号（规则）；失败则空。 |
| `MemoryService._rerank_emotion` | method | 910 | `def _rerank_emotion(self, memories: list[Memory], *, query: str='', enable: bool=False, limit: int \| None=None, query_pack: dict[str, Any] \| None=None) -> list[Memory]`  |
| `MemoryService.build_context` | method | 938 | `def build_context(self, body: ContextBuildIn) -> ContextBuildOut`  |
| `MemoryService.feedback` | method | 1105 | `def feedback(self, body: FeedbackIn) -> dict[str, Any]`  |
| `MemoryService._create_task_conn` | method | 1162 | `def _create_task_conn(self, conn: sqlite3.Connection, body: TaskCreateIn) -> Task`  |
| `MemoryService.create_task` | method | 1186 | `def create_task(self, body: TaskCreateIn) -> Task`  |
| `MemoryService.get_task` | method | 1190 | `def get_task(self, task_id: str) -> Task`  |
| `MemoryService.link_memories` | method | 1235 | `def link_memories(self, *, from_id: str, to_id: str, relation: str, note: str='', valid_from: str \| None=None, valid_until: str \| None=None, confidence: float \| None=None, metadata: dict[str, Any] \| None=None, dry_run: bool=False) -> dict[str, Any]` 写入 memory_relations（同一库）。dry_run 只校验不落盘。 |
| `MemoryService.list_relations` | method | 1296 | `def list_relations(self, memory_id: str, *, limit: int=40) -> list[dict[str, Any]]`  |
| `MemoryService.store_change_candidates` | method | 1329 | `def store_change_candidates(self, *, observation_id: str, candidates: list[dict[str, Any]], dry_run: bool=True, applied: list[dict[str, Any]] \| None=None) -> int` 把变化候选写入 change_candidates（运行审计，非个人记忆正文）。 |
| `MemoryService.store_emotion_candidates` | method | 1371 | `def store_emotion_candidates(self, *, observation_id: str, candidates: list[dict[str, Any]], shadow_only: bool=True) -> int` 情绪候选写入 emotion_candidates（审计，非 LT）。 |
| `MemoryService.list_emotion_candidates` | method | 1408 | `def list_emotion_candidates(self, *, limit: int=40, written: bool \| None=False) -> list[dict[str, Any]]`  |
| `MemoryService.list_change_candidates` | method | 1453 | `def list_change_candidates(self, *, limit: int=40, applied: bool \| None=False, change_types: list[str] \| None=None) -> list[dict[str, Any]]` 列出变化候选（审计表）。applied=None 表示不限。 |
| `MemoryService.store_change_plan` | method | 1513 | `def store_change_plan(self, plan: dict[str, Any]) -> str` 持久化 ChangePlan（治理审计表）。 |
| `MemoryService.get_change_plan` | method | 1544 | `def get_change_plan(self, plan_id: str) -> dict[str, Any] \| None`  |
| `MemoryService.list_change_plans` | method | 1576 | `def list_change_plans(self, *, limit: int=40, execution_status: str \| None=None) -> list[dict[str, Any]]`  |
| `MemoryService.update_change_plan` | method | 1602 | `def update_change_plan(self, plan_id: str, *, execution_status: str \| None=None, verification_status: str \| None=None, rollback_reference: str \| None=None, payload_patch: dict[str, Any] \| None=None) -> dict[str, Any] \| None`  |
| `MemoryService.query_related_for_context` | method | 1641 | `def query_related_for_context(self, memory_ids: list[str], *, limit: int=6) -> list[Memory]` P3：按关系边补充关联记忆（supersedes/located_at/depends_on 等）。 |
| `MemoryService.health` | method | 1674 | `def health(self) -> dict[str, Any]`  |
| `MemoryService.service_contract` | method | 1733 | `def service_contract(self) -> dict[str, Any]`  |
| `MemoryService.mark_emotion_candidates_written` | method | 1738 | `def mark_emotion_candidates_written(self, observation_id: str, *, memory_id: str \| None=None) -> int` P3：情绪候选已 propose 后标记 written（审计，不改记忆内容）。 |
| `MemoryService.store_cognitive_schema` | method | 1780 | `def store_cognitive_schema(self, schema: dict[str, Any]) -> str` 持久化认知图式（规律/假设；证据只引用 memory_id）。 |
| `MemoryService.get_cognitive_schema` | method | 1847 | `def get_cognitive_schema(self, schema_id: str) -> dict[str, Any] \| None`  |
| `MemoryService.list_cognitive_schemas` | method | 1877 | `def list_cognitive_schemas(self, *, limit: int=40, state: str \| None=None, schema_type: str \| None=None) -> list[dict[str, Any]]`  |
| `MemoryService.update_cognitive_schema` | method | 1907 | `def update_cognitive_schema(self, schema_id: str, *, patch: dict[str, Any] \| None=None, state: str \| None=None, change_type: str='REFINE', reason: str='') -> dict[str, Any] \| None`  |
| `MemoryService.store_cognitive_change_plan` | method | 1964 | `def store_cognitive_change_plan(self, plan: dict[str, Any]) -> str`  |
| `MemoryService.get_cognitive_change_plan` | method | 1998 | `def get_cognitive_change_plan(self, plan_id: str) -> dict[str, Any] \| None`  |
| `MemoryService.list_cognitive_change_plans` | method | 2026 | `def list_cognitive_change_plans(self, *, limit: int=40, status: str \| None=None) -> list[dict[str, Any]]`  |
| `MemoryService.update_cognitive_change_plan` | method | 2052 | `def update_cognitive_change_plan(self, plan_id: str, *, status: str \| None=None, payload_patch: dict[str, Any] \| None=None) -> dict[str, Any] \| None`  |
| `MemoryService.count_cognitive_schemas` | method | 2080 | `def count_cognitive_schemas(self) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.emotion_extract`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_from_text`
- `cognitive_memory.domain.emotion`
- `cognitive_memory.domain.emotion.emotion_retrieval_score`
- `cognitive_memory.domain.emotion.get_mnemosyne`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.ContextBuildOut`
- `cognitive_memory.domain.models.FeedbackIn`
- `cognitive_memory.domain.models.Memory`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.models.Observation`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.Task`
- `cognitive_memory.domain.models.TaskCreateIn`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.attach_spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.spatiotemporal_score`
- `cognitive_memory.domains.retrieval`
- `cognitive_memory.domains.retrieval.apply_domain_gate`
- `cognitive_memory.domains.retrieval.boost_music_domain`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.evidence`
- `cognitive_memory.evidence.EvidenceAttachIn`
- `cognitive_memory.evidence.attach_evidence`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.evidence.list_evidence_for_memory`
- `cognitive_memory.evidence.source_contract`
- `cognitive_memory.evidence.source_contract.attach_source_contract`
- `cognitive_memory.evidence.source_contract.content_hash_of`
- `cognitive_memory.evidence.source_contract.normalize_coverage`
- `cognitive_memory.evidence.source_contract.normalize_source_ref`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.AuthorityTransitionError`
- `cognitive_memory.governance.authority.get_authority`
- `cognitive_memory.governance.authority.transition_authority`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.assert_allow_store`
- `cognitive_memory.governance.workspace`
- `cognitive_memory.governance.workspace.assert_workspace_authorized`
- `cognitive_memory.ingestion.normalize`
- `cognitive_memory.ingestion.normalize.normalize_observation`
- `cognitive_memory.ingestion.pipeline`
- `cognitive_memory.ingestion.pipeline.coerce_long_term_status`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.list_banks`
- `cognitive_memory.memory.banks.normalize_bank_id`
- `cognitive_memory.memory.banks.resolve_search_banks`
- `cognitive_memory.memory.contract`
- `cognitive_memory.memory.contract.contract_snapshot`
- `cognitive_memory.memory.shallow`
- `cognitive_memory.memory.shallow.create_shallow`
- `cognitive_memory.memory.shallow.is_external_perception`
- `cognitive_memory.retrieval.context_budget`
- `cognitive_memory.retrieval.context_budget.build_context_envelope`
- `cognitive_memory.retrieval.context_budget.estimate_tokens_chars`
- `cognitive_memory.retrieval.context_budget.normalize_budget_config`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `cognitive_memory.tms.tombstone`
- `cognitive_memory.tms.tombstone.cascade_memory_invalidated`
- `cognitive_memory.tracing.health_probes`
- `cognitive_memory.tracing.health_probes.CognitiveHealthProbes`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `re`
- `sqlite3`
- `typing`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.domain.emotion](../domain/emotion.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)
- [cognitive_memory.domains.retrieval](../domains/retrieval.md)
- [cognitive_memory.events.bus](../events/bus.md)
- [cognitive_memory.evidence](../evidence/__init__.md)
- [cognitive_memory.evidence.derivation](../evidence/derivation.md)
- [cognitive_memory.evidence.source_contract](../evidence/source_contract.md)
- [cognitive_memory.governance.authority](../governance/authority.md)
- [cognitive_memory.governance.policy](../governance/policy.md)
- [cognitive_memory.governance.workspace](../governance/workspace.md)
- [cognitive_memory.ingestion.normalize](../ingestion/normalize.md)
- [cognitive_memory.ingestion.pipeline](../ingestion/pipeline.md)
- [cognitive_memory.memory.banks](../memory/banks.md)
- [cognitive_memory.memory.contract](../memory/contract.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)
- [cognitive_memory.retrieval.context_budget](../retrieval/context_budget.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.storage.ids](../storage/ids.md)
- [cognitive_memory.tms.tombstone](../tms/tombstone.md)
- [cognitive_memory.tracing.health_probes](../tracing/health_probes.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.cognition.change_detect](../cognition/change_detect.md)
- [cognitive_memory.cognition.change_plan](../cognition/change_plan.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.cognition.emotion_patterns](../cognition/emotion_patterns.md)
- [cognitive_memory.cognition.feedback_learning](../cognition/feedback_learning.md)
- [cognitive_memory.cognition.metacognition](../cognition/metacognition.md)
- [cognitive_memory.cognition.persistence](../cognition/persistence.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.cognition.reevaluate](../cognition/reevaluate.md)
- [cognitive_memory.cognition.schema_discovery](../cognition/schema_discovery.md)
- [cognitive_memory.cognition.schema_evolution](../cognition/schema_evolution.md)
- [cognitive_memory.cognition.schema_network](../cognition/schema_network.md)
- [cognitive_memory.cognition.schema_ops](../cognition/schema_ops.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive_memory.mcp.server](../mcp/server.md)
- [cognitive_memory.migration.text_book_import](../migration/text_book_import.md)
- [cognitive_memory.retrieval.pipeline](../retrieval/pipeline.md)
- [cognitive_memory.tms.schema_bridge](../tms/schema_bridge.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_staging_dedupe_rollback](../../../tests/unit/test_staging_dedupe_rollback.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_memory_continuity_e2e](../../../tests/contract/test_memory_continuity_e2e.md)
- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/core/service.py`](../../../../../service/src/cognitive_memory/core/service.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
