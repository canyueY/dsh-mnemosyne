# cognitive_memory.migration.mem0_adapter

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/mem0_adapter.py`](../../../../../service/src/cognitive_memory/migration/mem0_adapter.py) · 39 行 · hash `b523f23c772a`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/mem0_adapter.md` |
| 源码路径 | `service/src/cognitive_memory/migration/mem0_adapter.py` |
| 模块 | `cognitive_memory.migration.mem0_adapter` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 39 |

## 2. 职责

Mem0 Adapter（E4.4）：经 Interchange，禁止直写 SQLite。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `iter_mem0_payloads` | function | 11 | `def iter_mem0_payloads(items: list[dict[str, Any]] \| None, *, source_system: str='mem0') -> Iterator[InterchangeRecord]` 将 Mem0 风格导出条目转为 Interchange（不触达宿主 mem0_memory 写路径）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.migration.interchange`
- `cognitive_memory.migration.interchange.InterchangeRecord`
- `typing`
- `typing.Any`
- `typing.Iterator`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration.interchange](interchange.md)

## 5. 被谁使用

- [cognitive_memory.migration.manager](manager.md)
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

直接打开 [`service/src/cognitive_memory/migration/mem0_adapter.py`](../../../../../service/src/cognitive_memory/migration/mem0_adapter.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
