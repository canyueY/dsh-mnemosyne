# cognitive_memory.migration.sink

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/sink.py`](../../../../../service/src/cognitive_memory/migration/sink.py) · 132 行 · hash `ad1af12acb78`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/sink.md` |
| 源码路径 | `service/src/cognitive_memory/migration/sink.py` |
| 模块 | `cognitive_memory.migration.sink` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 132 |

## 2. 职责

迁移写入端：进程内 MemoryService / 可替换协议。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MigrationSink` | class | 13 | `class MigrationSink`  |
| `MigrationSink.write` | method | 14 | `def write(self, mapped: MappedRecord, *, dry_run: bool=False) -> WriteResult`  |
| `_WriteRejected` | class | 17 | `class _WriteRejected`  |
| `_WriteRejected.__init__` | method | 18 | `def __init__(self, result)`  |
| `transactional_write` | function | 22 | `def transactional_write(fn)`  |
| `InProcessSink` | class | 36 | `class InProcessSink` 写入本地 `MemoryService`（capture_observation + propose_memory）。 |
| `InProcessSink.__init__` | method | 39 | `def __init__(self, service: Any, *, producer: str='migrate.amem') -> None`  |
| `InProcessSink.write` | method | 44 | `def write(self, mapped: MappedRecord, *, dry_run: bool=False) -> WriteResult`  |
| `RecordingSink` | class | 108 | `class RecordingSink` 测试用：只记录调用，不落库。 |
| `RecordingSink.__init__` | method | 111 | `def __init__(self) -> None`  |
| `RecordingSink.write` | method | 114 | `def write(self, mapped: MappedRecord, *, dry_run: bool=False) -> WriteResult`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.migration.mapping`
- `cognitive_memory.migration.mapping.truncate_for_memory`
- `cognitive_memory.migration.mapping.truncate_for_observation`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.MappedRecord`
- `cognitive_memory.migration.models.WriteResult`
- `functools`
- `functools.wraps`
- `typing`
- `typing.Any`
- `typing.Protocol`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.migration.mapping](mapping.md)
- [cognitive_memory.migration.models](models.md)

## 5. 被谁使用

- [cognitive_memory.cli](../cli.md)
- [cognitive_memory.migration.engine](engine.md)
- [cognitive_memory.migration.staging](staging.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/sink.py`](../../../../../service/src/cognitive_memory/migration/sink.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
