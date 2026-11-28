# cognitive_memory.migration.engine

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/engine.py`](../../../../../service/src/cognitive_memory/migration/engine.py) · 166 行 · hash `ac684c51afc2`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/engine.md` |
| 源码路径 | `service/src/cognitive_memory/migration/engine.py` |
| 模块 | `cognitive_memory.migration.engine` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 166 |

## 2. 职责

记忆迁移引擎：导源 → 映射 → 校验 → 断点续跑 → 写入 → 报告。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 18 | `def _now() -> str`  |
| `MigrationConfig` | class | 23 | `class MigrationConfig`  |
| `MigrationReport` | class | 35 | `class MigrationReport`  |
| `MigrationReport.to_dict` | method | 49 | `def to_dict(self) -> dict[str, Any]`  |
| `MemoryMigrationEngine` | class | 53 | `class MemoryMigrationEngine` A-MEM（或 JSONL）→ Mnemosyne / cognitive-memory 迁移编排器。 |
| `MemoryMigrationEngine.__init__` | method | 56 | `def __init__(self, sink: MigrationSink, *, config: MigrationConfig \| None=None) -> None`  |
| `MemoryMigrationEngine.from_service` | method | 66 | `def from_service(cls, service: Any, *, config: MigrationConfig \| None=None) -> MemoryMigrationEngine`  |
| `MemoryMigrationEngine.run` | method | 75 | `def run(self, records: Iterable[SourceRecord]) -> MigrationReport`  |
| `MemoryMigrationEngine._write_one` | method | 130 | `def _write_one(self, mapped: MappedRecord) -> WriteResult`  |
| `MemoryMigrationEngine._accumulate` | method | 133 | `def _accumulate(self, report: MigrationReport, result: WriteResult, checkpoint: CheckpointStore \| None) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.migration.checkpoint`
- `cognitive_memory.migration.checkpoint.CheckpointStore`
- `cognitive_memory.migration.mapping`
- `cognitive_memory.migration.mapping.map_source_record`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.MappedRecord`
- `cognitive_memory.migration.models.SourceRecord`
- `cognitive_memory.migration.models.WriteResult`
- `cognitive_memory.migration.sink`
- `cognitive_memory.migration.sink.InProcessSink`
- `cognitive_memory.migration.sink.MigrationSink`
- `dataclasses`
- `dataclasses.asdict`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`
- `typing.Iterable`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration.checkpoint](checkpoint.md)
- [cognitive_memory.migration.mapping](mapping.md)
- [cognitive_memory.migration.models](models.md)
- [cognitive_memory.migration.sink](sink.md)

## 5. 被谁使用

- [cognitive_memory.migration.staging](staging.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/engine.py`](../../../../../service/src/cognitive_memory/migration/engine.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
