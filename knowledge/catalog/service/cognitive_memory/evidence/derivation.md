# cognitive_memory.evidence.derivation

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/evidence/derivation.py`](../../../../../service/src/cognitive_memory/evidence/derivation.py) · 422 行 · hash `8c6bf4e9e56d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/evidence/derivation.md` |
| 源码路径 | `service/src/cognitive_memory/evidence/derivation.py` |
| 模块 | `cognitive_memory.evidence.derivation` |
| 分类 | `service/evidence` |
| 文档类型 | `service` |
| 行数 | 422 |

## 2. 职责

DerivationManifest：派生依赖、修订失效与提交时重查（E02）。

源变化先阻止旧产物作为当前证据，再异步重建；重建失败不恢复 current。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `FRESHNESS_CURRENT` | constant | 17 | `FRESHNESS_CURRENT = 'current'`  |
| `FRESHNESS_STALE` | constant | 18 | `FRESHNESS_STALE = 'stale'`  |
| `FRESHNESS_REBUILDING` | constant | 19 | `FRESHNESS_REBUILDING = 'rebuilding'`  |
| `FRESHNESS_FAILED` | constant | 20 | `FRESHNESS_FAILED = 'failed'`  |
| `_FRESH` | constant | 21 | `_FRESH = {FRESHNESS_CURRENT, FRESHNESS_STALE, FRESHNESS_REBUILDING, FRESHNESS_FAILED}`  |
| `_now` | function | 24 | `def _now() -> str`  |
| `_new_id` | function | 28 | `def _new_id(prefix: str='drv') -> str`  |
| `config_hash_of` | function | 32 | `def config_hash_of(config: dict[str, Any] \| None) -> str`  |
| `DerivationStore` | class | 37 | `class DerivationStore`  |
| `DerivationStore.__init__` | method | 38 | `def __init__(self, db: Database) -> None`  |
| `DerivationStore.register` | method | 42 | `def register(self, *, artifact_kind: str, dependencies: list[dict[str, Any]], processor_version: str, config: dict[str, Any] \| None=None, bank_id: str='personal', cursor: str \| None=None, derived_id: str \| None=None, payload: dict[str, Any] \| None=None, freshness: str=FRESHNESS_CURRENT) -> dict[str, Any]`  |
| `DerivationStore.get` | method | 103 | `def get(self, derived_id: str) -> dict[str, Any] \| None`  |
| `DerivationStore.list_by_dependency` | method | 111 | `def list_by_dependency(self, dep_id: str, *, bank_id: str \| None=None) -> list[dict[str, Any]]`  |
| `DerivationStore.is_usable_current_evidence` | method | 123 | `def is_usable_current_evidence(self, derived_id: str) -> dict[str, Any]`  |
| `DerivationStore.mark_stale_for_source` | method | 144 | `def mark_stale_for_source(self, source_id: str, *, new_revision: str, reason: str='source_revised', bank_id: str \| None=None) -> dict[str, Any]` 源修订：依赖该源的派生物立即不可作当前证据。 |
| `DerivationStore.begin_rebuild` | method | 177 | `def begin_rebuild(self, derived_id: str) -> dict[str, Any]`  |
| `DerivationStore.finish_rebuild` | method | 192 | `def finish_rebuild(self, derived_id: str, *, success: bool, dependencies: list[dict[str, Any]] \| None=None, reason: str='', payload: dict[str, Any] \| None=None) -> dict[str, Any]` 重建成功 → current；失败 → failed（不恢复旧 current）。 |
| `DerivationStore.revise_source` | method | 245 | `def revise_source(self, source_id: str, *, new_revision: str, content_hash: str='', bank_id: str='personal', rebuild: bool=True, rebuild_succeeds: bool \| None=None) -> dict[str, Any]` 原子：标记依赖 stale →（可选）重建；失败则仍过期。 |
| `DerivationStore.record_tombstone` | method | 280 | `def record_tombstone(self, *, root_source_id: str, content_hash: str='', bank_id: str='personal', reason: str='authorized_delete', actor: str='system') -> dict[str, Any]`  |
| `DerivationStore.is_tombstoned` | method | 309 | `def is_tombstoned(self, *, root_source_id: str, content_hash: str='', bank_id: str='personal') -> dict[str, Any]`  |
| `DerivationStore.guard_reimport` | method | 344 | `def guard_reimport(self, *, root_source_id: str, content_hash: str='', bank_id: str='personal') -> dict[str, Any]`  |
| `DerivationStore.recheck_revisions` | method | 363 | `def recheck_revisions(self, expected: list[dict[str, Any]], *, current_revisions: dict[str, str]) -> dict[str, Any]` 提交边界重查：处理中源变更 → 结果不可 chosen。 |
| `DerivationStore._row` | method | 401 | `def _row(self, row: Any) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.cognition.session_checkpoint](../cognition/session_checkpoint.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.evidence](__init__.md)
- [cognitive_memory.evidence.object_store](object_store.md)
- [cognitive_memory.migration.text_book_import](../migration/text_book_import.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/evidence/derivation.py`](../../../../../service/src/cognitive_memory/evidence/derivation.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
