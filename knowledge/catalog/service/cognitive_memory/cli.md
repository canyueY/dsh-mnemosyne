# cognitive_memory.cli

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cli.py`](../../../../service/src/cognitive_memory/cli.py) · 278 行 · hash `f0aa985b1477`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cli.md` |
| 源码路径 | `service/src/cognitive_memory/cli.py` |
| 模块 | `cognitive_memory.cli` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 278 |

## 2. 职责

运维 CLI：备份 / 恢复 / 迁移 / 健康检查。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now_stamp` | function | 14 | `def _now_stamp() -> str`  |
| `cmd_backup` | function | 18 | `def cmd_backup(args: argparse.Namespace) -> int` 备份 memory.db + node 配置/runtime 元数据为目录包（非仅 sqlite）。 |
| `_node_running` | function | 83 | `def _node_running(data_root: Path) -> dict`  |
| `cmd_restore` | function | 106 | `def cmd_restore(args: argparse.Namespace) -> int`  |
| `cmd_health` | function | 169 | `def cmd_health(args: argparse.Namespace) -> int`  |
| `cmd_migrate_amem` | function | 178 | `def cmd_migrate_amem(args: argparse.Namespace) -> int` A-MEM / JSONL → 认知记忆：走 MemoryMigrationEngine。 |
| `main` | function | 233 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.migration`
- `cognitive_memory.migration.MemoryMigrationEngine`
- `cognitive_memory.migration.MigrationConfig`
- `cognitive_memory.migration.sink`
- `cognitive_memory.migration.sink.RecordingSink`
- `cognitive_memory.migration.sources`
- `cognitive_memory.migration.sources.load_source`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.ensure_layout`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `shutil`
- `sqlite3`
- `sys`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](bootstrap.md)
- [cognitive_memory.migration](migration/__init__.md)
- [cognitive_memory.migration.sink](migration/sink.md)
- [cognitive_memory.migration.sources](migration/sources.md)
- [cognitive_memory.storage.paths](storage/paths.md)

## 5. 被谁使用

- [mnemosyne_backup_restore_drill](../../service-scripts/mnemosyne_backup_restore_drill.md)
- [mnemosyne_production_backup_signoff](../../service-scripts/mnemosyne_production_backup_signoff.md)
- [cognitive_memory.node_cli](node_cli.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cli.py`](../../../../service/src/cognitive_memory/cli.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
