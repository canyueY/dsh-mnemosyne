# cognitive_memory.migration.mapping

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/mapping.py`](../../../../../service/src/cognitive_memory/migration/mapping.py) · 91 行 · hash `c4362ec85b23`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/mapping.md` |
| 源码路径 | `service/src/cognitive_memory/migration/mapping.py` |
| 模块 | `cognitive_memory.migration.mapping` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 91 |

## 2. 职责

A-MEM 记录 → 认知记忆 Observation / Memory 映射。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_EPISODIC_HINTS` | constant | 9 | `_EPISODIC_HINTS = ('event', 'episode', '日记', '对话', 'chat', 'session', 'episodic')`  |
| `_PROCEDURAL_HINTS` | constant | 10 | `_PROCEDURAL_HINTS = ('how', '步骤', 'procedure', 'skill', '习惯', 'workflow')`  |
| `_WORKING_HINTS` | constant | 11 | `_WORKING_HINTS = ('todo', '临时', 'working', 'scratch')`  |
| `_infer_memory_type` | function | 14 | `def _infer_memory_type(tags: list[str], content: str) -> str`  |
| `map_source_record` | function | 26 | `def map_source_record(record: SourceRecord, *, producer: str='migrate.amem', min_content_len: int=2, content_obs_limit: int=4000, content_mem_limit: int=2000) -> MappedRecord`  |
| `truncate_for_observation` | function | 85 | `def truncate_for_observation(content: str, limit: int=4000) -> str`  |
| `truncate_for_memory` | function | 89 | `def truncate_for_memory(content: str, limit: int=2000) -> str`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.MappedRecord`
- `cognitive_memory.migration.models.SourceRecord`
- `hashlib`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration.models](models.md)

## 5. 被谁使用

- [cognitive_memory.migration.engine](engine.md)
- [cognitive_memory.migration.sink](sink.md)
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

直接打开 [`service/src/cognitive_memory/migration/mapping.py`](../../../../../service/src/cognitive_memory/migration/mapping.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
