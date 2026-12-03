# cognitive_memory.migration.text_book_import

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/text_book_import.py`](../../../../../service/src/cognitive_memory/migration/text_book_import.py) · 332 行 · hash `82fcde59b977`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/text_book_import.md` |
| 源码路径 | `service/src/cognitive_memory/migration/text_book_import.py` |
| 模块 | `cognitive_memory.migration.text_book_import` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 332 |

## 2. 职责

书籍 TXT 分阶段导入（E14）。

复用 staging 语义：中断恢复幂等；对账明确；不双正式注入。
源修订走 E02 tombstone/失效；权限/删除标记不可绕过。
不读用户真实旧库——仅导入调用方提供的 UTF-8 文本。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 27 | `def _now() -> str`  |
| `TextBookImportPipeline` | class | 31 | `class TextBookImportPipeline`  |
| `TextBookImportPipeline.__init__` | method | 32 | `def __init__(self, db: Database, service: MemoryService \| None=None) -> None`  |
| `TextBookImportPipeline.stage` | method | 38 | `def stage(self, *, book_id: str, text: str, revision: str, title: str='', author: str='author', batch_id: str \| None=None) -> dict[str, Any]`  |
| `TextBookImportPipeline.commit` | method | 140 | `def commit(self, batch_id: str, *, resume_from_watermark: bool=True, bank_id: str='personal', actor_banks: list[str] \| None=None, crash_after: int \| None=None) -> dict[str, Any]`  |
| `TextBookImportPipeline.reimport_revision` | method | 274 | `def reimport_revision(self, *, book_id: str, text: str, old_revision: str, new_revision: str, bank_id: str='personal', actor_banks: list[str] \| None=None) -> dict[str, Any]` rev1→rev2：走 E02 失效，权限/tombstone 不可绕过。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domains.text_book`
- `cognitive_memory.domains.text_book.author_claim_from_paragraph`
- `cognitive_memory.domains.text_book.content_hash`
- `cognitive_memory.domains.text_book.parse_text_book`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domains.text_book](../domains/text_book.md)
- [cognitive_memory.evidence.derivation](../evidence/derivation.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)

## 6. 契约事实

### 数据库表

- `text_book_import_batches`
- `text_book_import_items`


## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/text_book_import.py`](../../../../../service/src/cognitive_memory/migration/text_book_import.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
