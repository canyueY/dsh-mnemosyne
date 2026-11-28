# cognitive_memory.migration.compat_gateway

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/compat_gateway.py`](../../../../../service/src/cognitive_memory/migration/compat_gateway.py) · 99 行 · hash `a47f22845c17`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/compat_gateway.md` |
| 源码路径 | `service/src/cognitive_memory/migration/compat_gateway.py` |
| 模块 | `cognitive_memory.migration.compat_gateway` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 99 |

## 2. 职责

Compatibility Gateway（E4.6）：只读 / 单向；双向默认关闭。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CompatMode` | class | 11 | `class CompatMode`  |
| `CompatGateway` | class | 19 | `class CompatGateway`  |
| `CompatGateway.add` | method | 25 | `def add(self, content: str, *, bank_id='personal', metadata=None, idempotency_key=None)`  |
| `CompatGateway.search` | method | 41 | `def search(self, query: str, *, bank_id='personal', limit=10)`  |
| `CompatGateway.get` | method | 51 | `def get(self, memory_id: str)`  |
| `CompatGateway.delete` | method | 56 | `def delete(self, memory_id: str, *, hard=False)`  |
| `CompatGateway.allow_read_legacy` | method | 62 | `def allow_read_legacy(self) -> bool`  |
| `CompatGateway.allow_write_mnemosyne_from_legacy` | method | 69 | `def allow_write_mnemosyne_from_legacy(self) -> bool`  |
| `CompatGateway.allow_write_legacy_from_mnemosyne` | method | 72 | `def allow_write_legacy_from_mnemosyne(self) -> bool`  |
| `CompatGateway.set_mode` | method | 75 | `def set_mode(self, mode: str \| CompatMode, *, allow_dual: bool=False) -> dict[str, Any]`  |
| `CompatGateway.snapshot` | method | 86 | `def snapshot(self) -> dict[str, Any]`  |
| `GATEWAY` | constant | 98 | `GATEWAY = CompatGateway()`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `dataclasses`
- `dataclasses.dataclass`
- `enum`
- `enum.Enum`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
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

直接打开 [`service/src/cognitive_memory/migration/compat_gateway.py`](../../../../../service/src/cognitive_memory/migration/compat_gateway.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
