# cognitive_memory.migration.staging

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/staging.py`](../../../../../service/src/cognitive_memory/migration/staging.py) · 378 行 · hash `f4e698c2cc3a`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/staging.md` |
| 源码路径 | `service/src/cognitive_memory/migration/staging.py` |
| 模块 | `cognitive_memory.migration.staging` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 378 |

## 2. 职责

Staging + Approval + Checksum（E4.2）：未批准不得 Commit；支持 dedupe 与分层回滚。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `StagingState` | class | 23 | `class StagingState`  |
| `ROLLBACK_LAYERS` | constant | 33 | `ROLLBACK_LAYERS = ('soft', 'hard')`  |
| `_now` | function | 36 | `def _now() -> str`  |
| `_record_text` | function | 40 | `def _record_text(rec: dict[str, Any]) -> str`  |
| `_source_key` | function | 49 | `def _source_key(rec: dict[str, Any]) -> str`  |
| `_content_key` | function | 55 | `def _content_key(rec: dict[str, Any]) -> str`  |
| `dedupe_records` | function | 60 | `def dedupe_records(records: Iterable[dict[str, Any]], *, strategy: str='source_then_content') -> tuple[list[dict[str, Any]], dict[str, Any]]` 精细去重：默认先按 source_system+source_record_id，再按正文 hash。 strategy: - source: 仅 source key - content: 仅正文 hash - source_then_content: 先 source，再 content（默认） - none: 不… |
| `StagingBatch` | class | 123 | `class StagingBatch`  |
| `StagingBatch.recompute_checksum` | method | 138 | `def recompute_checksum(self) -> str`  |
| `StagingBatch.to_dict` | method | 143 | `def to_dict(self) -> dict[str, Any]`  |
| `StagingBatch.from_dict` | method | 147 | `def from_dict(cls, data: dict[str, Any]) -> 'StagingBatch'`  |
| `StagingStore` | class | 165 | `class StagingStore`  |
| `StagingStore.__init__` | method | 166 | `def __init__(self, root: Path)`  |
| `StagingStore._path` | method | 170 | `def _path(self, batch_id: str) -> Path`  |
| `StagingStore.save` | method | 175 | `def save(self, batch: StagingBatch) -> Path`  |
| `StagingStore.load` | method | 189 | `def load(self, batch_id: str) -> StagingBatch \| None`  |
| `preview_batch` | function | 196 | `def preview_batch(records: Iterable[InterchangeRecord \| SourceRecord \| dict[str, Any]], *, store: StagingStore \| None=None, reason: str='', dedupe: bool \| str=True) -> StagingBatch`  |
| `approve_batch` | function | 234 | `def approve_batch(batch: StagingBatch, *, actor: str='operator', expected_checksum: str \| None=None, store: StagingStore \| None=None) -> StagingBatch`  |
| `reject_batch` | function | 259 | `def reject_batch(batch: StagingBatch, *, reason: str='', store: StagingStore \| None=None) -> StagingBatch`  |
| `commit_batch` | function | 272 | `def commit_batch(batch: StagingBatch, *, service: Any \| None=None, dry_run: bool=False, store: StagingStore \| None=None) -> StagingBatch` 未 APPROVED 禁止 Commit。 |
| `rollback_batch` | function | 307 | `def rollback_batch(batch: StagingBatch, *, service: Any, layer: str='soft', store: StagingStore \| None=None, actor: str='operator') -> StagingBatch` 对已 Commit 批次分层回滚。 soft：记忆标 invalidated（可审计保留） hard：硬删除主表（仍保留版本审计语义由 service 决定） 仅处理 commit_report.written 中的 memory_id；无 id 的条目记入 skipped。 |

### `dedupe_records`

精细去重：默认先按 source_system+source_record_id，再按正文 hash。

strategy:
  - source: 仅 source key
  - content: 仅正文 hash
  - source_then_content: 先 source，再 content（默认）
  - none: 不去重

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.migration.engine`
- `cognitive_memory.migration.engine.MemoryMigrationEngine`
- `cognitive_memory.migration.engine.MigrationConfig`
- `cognitive_memory.migration.interchange`
- `cognitive_memory.migration.interchange.InterchangeRecord`
- `cognitive_memory.migration.interchange.parse_interchange`
- `cognitive_memory.migration.interchange.source_to_interchange`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.SourceRecord`
- `cognitive_memory.migration.sink`
- `cognitive_memory.migration.sink.RecordingSink`
- `dataclasses`
- `dataclasses.asdict`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `enum`
- `enum.Enum`
- `hashlib`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `re`
- `typing`
- `typing.Any`
- `typing.Iterable`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration.engine](engine.md)
- [cognitive_memory.migration.interchange](interchange.md)
- [cognitive_memory.migration.models](models.md)
- [cognitive_memory.migration.sink](sink.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.mcp.server](../mcp/server.md)
- [cognitive_memory.migration.manager](manager.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_staging_dedupe_rollback](../../../tests/unit/test_staging_dedupe_rollback.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_staging_dedupe_rollback](../../../tests/unit/test_staging_dedupe_rollback.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/staging.py`](../../../../../service/src/cognitive_memory/migration/staging.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
