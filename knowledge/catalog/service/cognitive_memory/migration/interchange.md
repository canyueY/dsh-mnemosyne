# cognitive_memory.migration.interchange

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/interchange.py`](../../../../../service/src/cognitive_memory/migration/interchange.py) · 168 行 · hash `4489458d4a04`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/interchange.md` |
| 源码路径 | `service/src/cognitive_memory/migration/interchange.py` |
| 模块 | `cognitive_memory.migration.interchange` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 168 |

## 2. 职责

Interchange Model v0（E4.1）：只描述外部数据；未知字段保留。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `INTERCHANGE_SCHEMA_VERSION` | constant | 13 | `INTERCHANGE_SCHEMA_VERSION = '1.0'`  |
| `KNOWN_TOP_LEVEL` | constant | 15 | `KNOWN_TOP_LEVEL = frozenset({'source_system', 'source_record_id', 'record_type', 'schema_version', 'content', 'provenance', 'time', 'extensions', 'raw_payload', 'tags', 'checksum`  |
| `InterchangeRecord` | class | 33 | `class InterchangeRecord`  |
| `InterchangeRecord.compute_checksum` | method | 46 | `def compute_checksum(self) -> str`  |
| `InterchangeRecord.with_checksum` | method | 57 | `def with_checksum(self) -> 'InterchangeRecord'`  |
| `InterchangeRecord.to_dict` | method | 61 | `def to_dict(self) -> dict[str, Any]`  |
| `InterchangeRecord.to_source_record` | method | 66 | `def to_source_record(self) -> SourceRecord`  |
| `parse_interchange` | function | 125 | `def parse_interchange(obj: dict[str, Any]) -> InterchangeRecord` 解析外部记录；未知顶层字段进入 extensions（保留）。 |
| `source_to_interchange` | function | 157 | `def source_to_interchange(record: SourceRecord, *, source_system: str='jsonl') -> InterchangeRecord`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy._parse_ts`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.BANK_CATALOG`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.SourceRecord`
- `dataclasses`
- `dataclasses.asdict`
- `dataclasses.dataclass`
- `dataclasses.field`
- `hashlib`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.policy](../governance/policy.md)
- [cognitive_memory.memory.banks](../memory/banks.md)
- [cognitive_memory.migration.models](models.md)

## 5. 被谁使用

- [cognitive_memory.migration.export_interchange](export_interchange.md)
- [cognitive_memory.migration.importers](importers.md)
- [cognitive_memory.migration.manager](manager.md)
- [cognitive_memory.migration.mem0_adapter](mem0_adapter.md)
- [cognitive_memory.migration.staging](staging.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/interchange.py`](../../../../../service/src/cognitive_memory/migration/interchange.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
