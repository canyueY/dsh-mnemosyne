# cognitive_memory.migration.manager

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/manager.py`](../../../../../service/src/cognitive_memory/migration/manager.py) · 129 行 · hash `a987d0347582`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/manager.md` |
| 源码路径 | `service/src/cognitive_memory/migration/manager.py` |
| 模块 | `cognitive_memory.migration.manager` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 129 |

## 2. 职责

Provider registry and file adoption lifecycle; source data is always read-only.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `PROVIDERS` | constant | 11 | `PROVIDERS = {'json': 'JSON array/object export', 'jsonl': 'JSON Lines export', 'csv': 'CSV export', 'markdown': 'Markdown notes', 'sqlite': 'SQLite memories table (read-onl`  |
| `read_provider` | function | 19 | `def read_provider(path, provider)`  |
| `inspect_source` | function | 65 | `def inspect_source(path, provider)`  |
| `verify_batch` | function | 72 | `def verify_batch(batch, service)`  |
| `cli_action` | function | 88 | `def cli_action(args)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.migration.importers`
- `cognitive_memory.migration.importers.iter_markdown`
- `cognitive_memory.migration.importers.iter_sqlite_table`
- `cognitive_memory.migration.interchange`
- `cognitive_memory.migration.interchange.InterchangeRecord`
- `cognitive_memory.migration.interchange.parse_interchange`
- `cognitive_memory.migration.mem0_adapter`
- `cognitive_memory.migration.mem0_adapter.iter_mem0_payloads`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.StagingStore`
- `cognitive_memory.migration.staging.approve_batch`
- `cognitive_memory.migration.staging.commit_batch`
- `cognitive_memory.migration.staging.preview_batch`
- `cognitive_memory.migration.staging.rollback_batch`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.default_data_root`
- `csv`
- `hashlib`
- `json`
- `pathlib`
- `pathlib.Path`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.migration.importers](importers.md)
- [cognitive_memory.migration.interchange](interchange.md)
- [cognitive_memory.migration.mem0_adapter](mem0_adapter.md)
- [cognitive_memory.migration.staging](staging.md)
- [cognitive_memory.storage.paths](../storage/paths.md)

## 5. 被谁使用

- [cognitive_memory.node_cli](../node_cli.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/manager.py`](../../../../../service/src/cognitive_memory/migration/manager.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
