# cognitive_memory.migration.export_interchange

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/export_interchange.py`](../../../../../service/src/cognitive_memory/migration/export_interchange.py) · 61 行 · hash `eac1955f28b9`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/export_interchange.md` |
| 源码路径 | `service/src/cognitive_memory/migration/export_interchange.py` |
| 模块 | `cognitive_memory.migration.export_interchange` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 61 |

## 2. 职责

导出 Interchange JSONL（E4.7 最小面；非完整 Admin UI）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `export_interchange_jsonl` | function | 13 | `def export_interchange_jsonl(records: Iterable[InterchangeRecord \| dict[str, Any]], path: Path) -> dict[str, Any]`  |
| `memories_to_interchange` | function | 31 | `def memories_to_interchange(service: Any, *, limit: int=500, enforce_forward_policy: bool=True) -> list[InterchangeRecord]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.filter_forwardable_memories`
- `cognitive_memory.migration.interchange`
- `cognitive_memory.migration.interchange.InterchangeRecord`
- `json`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`
- `typing.Iterable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.governance.policy](../governance/policy.md)
- [cognitive_memory.migration.interchange](interchange.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.node_cli](../node_cli.md)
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

直接打开 [`service/src/cognitive_memory/migration/export_interchange.py`](../../../../../service/src/cognitive_memory/migration/export_interchange.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
