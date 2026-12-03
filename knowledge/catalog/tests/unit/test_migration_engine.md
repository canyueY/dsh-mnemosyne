# unit.test_migration_engine

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_migration_engine.py`](../../../../service/tests/unit/test_migration_engine.py) · 126 行 · hash `fd420de0db77`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_migration_engine.md` |
| 源码路径 | `service/tests/unit/test_migration_engine.py` |
| 模块 | `unit.test_migration_engine` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 126 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `test_map_infers_episodic_from_tags` | function | 14 | `def test_map_infers_episodic_from_tags() -> None`  |
| `test_map_skips_short_content` | function | 24 | `def test_map_skips_short_content() -> None`  |
| `test_jsonl_source` | function | 29 | `def test_jsonl_source(tmp_path: Path) -> None`  |
| `test_engine_dry_run_and_resume` | function | 46 | `def test_engine_dry_run_and_resume(tmp_path: Path) -> None`  |
| `test_engine_limit` | function | 87 | `def test_engine_limit() -> None`  |
| `test_engine_inprocess_service` | function | 100 | `def test_engine_inprocess_service(tmp_path: Path) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.migration`
- `cognitive_memory.migration.MemoryMigrationEngine`
- `cognitive_memory.migration.MigrationConfig`
- `cognitive_memory.migration.SourceRecord`
- `cognitive_memory.migration.checkpoint`
- `cognitive_memory.migration.checkpoint.CheckpointStore`
- `cognitive_memory.migration.mapping`
- `cognitive_memory.migration.mapping.map_source_record`
- `cognitive_memory.migration.sink`
- `cognitive_memory.migration.sink.RecordingSink`
- `cognitive_memory.migration.sources`
- `cognitive_memory.migration.sources.iter_jsonl`
- `cognitive_memory.migration.sources.source_record_from_dict`
- `json`
- `pathlib`
- `pathlib.Path`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.migration](../../service/cognitive_memory/migration/__init__.md)
- [cognitive_memory.migration.checkpoint](../../service/cognitive_memory/migration/checkpoint.md)
- [cognitive_memory.migration.mapping](../../service/cognitive_memory/migration/mapping.md)
- [cognitive_memory.migration.sink](../../service/cognitive_memory/migration/sink.md)
- [cognitive_memory.migration.sources](../../service/cognitive_memory/migration/sources.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_migration_engine.py`](../../../../service/tests/unit/test_migration_engine.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
