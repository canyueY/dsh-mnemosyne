# legacy.dsh-plugin.service.src.mnemosyne.core.service

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/core/service.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/core/service.py) · 661 行 · hash `2620b22b184b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/core/service.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/core/service.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.core.service` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 661 |

## 2. 职责

MemoryService — 唯一业务核心（MCP / REST 共用）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 32 | `def _now() -> str`  |
| `_loads` | function | 36 | `def _loads(s: str \| None, default: Any) -> Any`  |
| `_CJK_RE` | constant | 45 | `_CJK_RE = re.compile('[\\u4e00-\\u9fff]')`  |
| `_QUERY_SPLIT_RE` | constant | 46 | `_QUERY_SPLIT_RE = re.compile('[\\s,，。.!！?？;；:：/\\\\\|]+')`  |
| `_query_terms` | function | 49 | `def _query_terms(query: str, *, max_terms: int=12) -> list[str]` Chinese has no spaces; derive 2-char shingles for LIKE fallback. |
| `ConflictError` | class | 74 | `class ConflictError`  |
| `ConflictError.__init__` | method | 75 | `def __init__(self, message: str, *, code: str='conflict')`  |
| `NotFoundError` | class | 80 | `class NotFoundError`  |
| `NotFoundError.__init__` | method | 81 | `def __init__(self, message: str)`  |
| `MemoryService` | class | 86 | `class MemoryService`  |
| `MemoryService.__init__` | method | 87 | `def __init__(self, db: Database, bus: EventBus \| None=None, *, context_token_budget: int=1200)`  |
| `MemoryService._row_memory` | method | 101 | `def _row_memory(self, row: sqlite3.Row) -> Memory`  |
| `MemoryService._idempotent_get` | method | 117 | `def _idempotent_get(self, conn: sqlite3.Connection, key: str \| None, scope: str) -> Any \| None`  |
| `MemoryService._idempotent_put` | method | 128 | `def _idempotent_put(self, conn: sqlite3.Connection, key: str \| None, scope: str, response: Any) -> None`  |
| `MemoryService._emit` | method | 141 | `def _emit(self, conn: sqlite3.Connection, event_type: str, payload: dict[str, Any], *, producer: str='mnemosyne', correlation_id: str \| None=None, causation_id: str \| None=None) -> str`  |
| `MemoryService._snapshot_version` | method | 192 | `def _snapshot_version(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService._fts_upsert` | method | 201 | `def _fts_upsert(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService.capture_observation` | method | 212 | `def capture_observation(self, body: ObservationIn) -> Observation`  |
| `MemoryService._insert_memory` | method | 283 | `def _insert_memory(self, conn: sqlite3.Connection, mem: Memory) -> None`  |
| `MemoryService.propose_memory` | method | 317 | `def propose_memory(self, body: MemoryProposeIn) -> Memory`  |
| `MemoryService.get_memory` | method | 358 | `def get_memory(self, memory_id: str, *, include_evidence: bool=False) -> dict[str, Any]`  |
| `MemoryService.update_memory` | method | 378 | `def update_memory(self, memory_id: str, body: MemoryUpdateIn) -> Memory`  |
| `MemoryService.forget_memory` | method | 432 | `def forget_memory(self, memory_id: str, *, hard: bool=False) -> dict[str, Any]` 软删除默认：invalidated；hard=True 时清理主表+FTS+证据（版本保留审计）。 |
| `MemoryService.search` | method | 450 | `def search(self, q: SearchQuery) -> list[Memory]`  |
| `MemoryService.build_context` | method | 526 | `def build_context(self, body: ContextBuildIn) -> ContextBuildOut`  |
| `MemoryService.feedback` | method | 560 | `def feedback(self, body: FeedbackIn) -> dict[str, Any]`  |
| `MemoryService._create_task_conn` | method | 602 | `def _create_task_conn(self, conn: sqlite3.Connection, body: TaskCreateIn) -> Task`  |
| `MemoryService.create_task` | method | 626 | `def create_task(self, body: TaskCreateIn) -> Task`  |
| `MemoryService.get_task` | method | 630 | `def get_task(self, task_id: str) -> Task`  |
| `MemoryService.health` | method | 645 | `def health(self) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.ContextBuildIn`
- `mnemosyne.domain.models.ContextBuildOut`
- `mnemosyne.domain.models.FeedbackIn`
- `mnemosyne.domain.models.Memory`
- `mnemosyne.domain.models.MemoryProposeIn`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryType`
- `mnemosyne.domain.models.MemoryUpdateIn`
- `mnemosyne.domain.models.Observation`
- `mnemosyne.domain.models.ObservationIn`
- `mnemosyne.domain.models.SearchQuery`
- `mnemosyne.domain.models.Task`
- `mnemosyne.domain.models.TaskCreateIn`
- `mnemosyne.events.bus`
- `mnemosyne.events.bus.EventBus`
- `mnemosyne.storage.db`
- `mnemosyne.storage.db.Database`
- `mnemosyne.storage.ids`
- `mnemosyne.storage.ids.new_id`
- `re`
- `sqlite3`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../../../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../../../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../../../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../../../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_external_agent](../../../../../../../tests/contract/test_external_agent.md)
- [contract.test_memory_continuity_e2e](../../../../../../../tests/contract/test_memory_continuity_e2e.md)
- [contract.test_staged_content_import](../../../../../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../../../../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_outbox_recovery](../../../../../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_adoption_manager](../../../../../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../../../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../../../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../../../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../../../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../../../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../../../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../../../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_cutover](../../../../../../../tests/unit/test_cutover.md)
- [unit.test_derived_freshness](../../../../../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../../../../../tests/unit/test_experience_loop.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/core/service.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/core/service.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
