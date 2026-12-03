# legacy.dsh-plugin.service.src.mnemosyne.storage.migrations

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.py) · 176 行 · hash `e6107eb7de00`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.storage.migrations` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 176 |

## 2. 职责

SQLite schema migrations（V1.0 核心表）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `apply_migrations` | function | 148 | `def apply_migrations(conn: sqlite3.Connection) -> list[str]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `sqlite3`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [legacy.dsh-plugin.service.src.mnemosyne.storage.db](db.md)

## 6. 契约事实

### 数据库表

- `events`
- `idempotency_keys`
- `inbox`
- `memories`
- `memory_evidence`
- `memory_feedback`
- `memory_relations`
- `memory_versions`
- `observations`
- `outbox`
- `schema_migrations`
- `tasks`


## 7. 关联测试

- [unit.test_theory_loops](../../../../../../../tests/unit/test_theory_loops.md)
- [unit.test_upgrade_compatibility](../../../../../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/migrations.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
