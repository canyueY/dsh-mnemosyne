# cognitive_memory.evidence.object_store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/evidence/object_store.py`](../../../../../service/src/cognitive_memory/evidence/object_store.py) · 500 行 · hash `c955ef3eb3b3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/evidence/object_store.md` |
| 源码路径 | `service/src/cognitive_memory/evidence/object_store.py` |
| 模块 | `cognitive_memory.evidence.object_store` |
| 分类 | `service/evidence` |
| 文档类型 | `service` |
| 行数 | 500 |

## 2. 职责

P3 Evidence objects — independent of Memory body.

Never invent provenance. Legacy memory_evidence maps as unknown|partial.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 18 | `def _now() -> str`  |
| `_new_id` | function | 22 | `def _new_id(prefix: str='evd') -> str`  |
| `fingerprint_of` | function | 26 | `def fingerprint_of(*, source_type: str, source_ref: str, content: str='') -> str`  |
| `independence_key_of` | function | 31 | `def independence_key_of(*, source_type: str, producer: str='', root_source_id: str='') -> str`  |
| `EvidenceObjectStore` | class | 38 | `class EvidenceObjectStore`  |
| `EvidenceObjectStore.__init__` | method | 39 | `def __init__(self, db: Database) -> None`  |
| `EvidenceObjectStore.create` | method | 43 | `def create(self, *, source_type: str, source_ref: str='', bank_id: str='personal', content_for_fingerprint: str='', producer: str='', root_source_id: str='', role_hint: str='support', validation_state: str='unverified', provenance_status: str \| None=None, chain: list[dict[str, Any]] \| None=None, metadata: dict[str, Any] \| None=None, legacy_memory_id: str \| None=None, security: dict[str, Any] \| None=None, revision: str \| None=None, source_role: str \| None=None, coverage: dict[str, Any] \| None=None, apply_source_contract: bool=False, certify_root: bool=False) -> dict[str, Any]` Create Evidence. provenance_status defaults: no source → unknown; else partial. |
| `EvidenceObjectStore.find_by_support_identity` | method | 187 | `def find_by_support_identity(self, *, root_source_id: str, revision: str='0', bank_id: str='personal', content_hash: str='') -> dict[str, Any] \| None` 按 root+revision（可选 content_hash）查找已有证据副本。 |
| `EvidenceObjectStore.independent_support_count` | method | 223 | `def independent_support_count(self, evidence_ids: list[str]) -> dict[str, Any]`  |
| `EvidenceObjectStore.create_from_observation` | method | 229 | `def create_from_observation(self, observation_id: str, *, bank_id: str='personal', producer: str='', legacy_memory_id: str \| None=None, content: str='', role_hint: str='support') -> dict[str, Any]`  |
| `EvidenceObjectStore.from_legacy_memory_link` | method | 258 | `def from_legacy_memory_link(self, *, memory_id: str, observation_id: str, relation: str='supports', bank_id: str='personal', producer: str='') -> dict[str, Any]` Map legacy memory_evidence → Evidence object (provenance never invented). |
| `EvidenceObjectStore.get` | method | 287 | `def get(self, evidence_id: str) -> dict[str, Any] \| None`  |
| `EvidenceObjectStore.find_by_fingerprint` | method | 294 | `def find_by_fingerprint(self, fingerprint: str, *, bank_id: str='personal') -> dict[str, Any] \| None`  |
| `EvidenceObjectStore.independence_conflict` | method | 308 | `def independence_conflict(self, evidence_ids: list[str]) -> dict[str, Any]` Same independence_key → not independent (P3 gate helper). |
| `EvidenceObjectStore.lineage` | method | 334 | `def lineage(self, evidence_id: str, *, max_nodes: int=64) -> dict[str, Any]` Resolve declared original roots across producers/types, never count a cycle. Root IDs are provenance declarations, not proof of source authenticity. Unknown/cyc… |
| `EvidenceObjectStore.assess` | method | 407 | `def assess(self, evidence_id: str, *, state: str, actor: str, provenance_chain: list[dict[str, Any]] \| None=None) -> dict[str, Any]` Explicit reviewer decision. Revocation is durable and invalidates dependencies. |
| `EvidenceObjectStore._row_to_dict` | method | 474 | `def _row_to_dict(self, row: Any) -> dict[str, Any]`  |

### `EvidenceObjectStore.lineage`

Resolve declared original roots across producers/types, never count a cycle.

Root IDs are provenance declarations, not proof of source authenticity.
Unknown/cyclic/missing/cross-bank ancestry fails closed.

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.evidence.source_contract`
- `cognitive_memory.evidence.source_contract.attach_source_contract`
- `cognitive_memory.evidence.source_contract.count_independent_supports`
- `cognitive_memory.evidence.source_contract.normalize_coverage`
- `cognitive_memory.evidence.source_contract.normalize_source_ref`
- `cognitive_memory.evidence.source_contract.support_identity_key`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `cognitive_memory.verification.assessment`
- `cognitive_memory.verification.assessment.assess_evidence`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.evidence.derivation](derivation.md)
- [cognitive_memory.evidence.source_contract](source_contract.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.tracing.service](../tracing/service.md)
- [cognitive_memory.verification.assessment](../verification/assessment.md)

## 5. 被谁使用

- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.evidence](__init__.md)
- [cognitive_memory.retrieval.live_eval](../retrieval/live_eval.md)
- [cognitive_memory.verification.assessment](../verification/assessment.md)
- [support](../../../tests/support.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [support](../../../tests/support.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/evidence/object_store.py`](../../../../../service/src/cognitive_memory/evidence/object_store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
