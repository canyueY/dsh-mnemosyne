# cognitive_memory.storage.provider

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/storage/provider.py`](../../../../../service/src/cognitive_memory/storage/provider.py) · 96 行 · hash `944b42e3fdc8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/storage/provider.md` |
| 源码路径 | `service/src/cognitive_memory/storage/provider.py` |
| 模块 | `cognitive_memory.storage.provider` |
| 分类 | `service/storage` |
| 文档类型 | `service` |
| 行数 | 96 |

## 2. 职责

Storage Provider 边界：组件/适配器只应经此接口访问持久化，禁止直连 sqlite3。

当前实现：SqliteStorageProvider 包装 Database（仍为单库；抽象为以后换后端留口）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `StorageProvider` | class | 18 | `class StorageProvider` 组件可见的最小存储面。 |
| `StorageProvider.data_dir` | method | 22 | `def data_dir(self) -> Path`  |
| `StorageProvider.db_path` | method | 25 | `def db_path(self) -> Path`  |
| `StorageProvider.connect` | method | 27 | `def connect(self) -> sqlite3.Connection`  |
| `StorageProvider.health` | method | 29 | `def health(self) -> dict[str, Any]`  |
| `StorageProvider.backup_db` | method | 31 | `def backup_db(self, dest: Path) -> dict[str, Any]`  |
| `SqliteStorageProvider` | class | 34 | `class SqliteStorageProvider` 默认 Provider：委托现有 Database，不暴露 raw path 给业务写逻辑以外的组件。 |
| `SqliteStorageProvider.__init__` | method | 37 | `def __init__(self, db: Database, *, data_dir: Path \| None=None)`  |
| `SqliteStorageProvider.from_data_dir` | method | 43 | `def from_data_dir(cls, data_dir: Path \| str, *, token: str='provider') -> 'SqliteStorageProvider'`  |
| `SqliteStorageProvider.database` | method | 51 | `def database(self) -> Database` 仅 Node 内核可用；组件代码应避免依赖此属性。 |
| `SqliteStorageProvider.data_dir` | method | 56 | `def data_dir(self) -> Path`  |
| `SqliteStorageProvider.db_path` | method | 60 | `def db_path(self) -> Path`  |
| `SqliteStorageProvider.connect` | method | 63 | `def connect(self) -> sqlite3.Connection`  |
| `SqliteStorageProvider.health` | method | 66 | `def health(self) -> dict[str, Any]`  |
| `SqliteStorageProvider.backup_db` | method | 75 | `def backup_db(self, dest: Path) -> dict[str, Any]`  |
| `assert_component_uses_provider` | function | 90 | `def assert_component_uses_provider(obj: Any) -> StorageProvider`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.ensure_layout`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `typing`
- `typing.Any`
- `typing.Protocol`
- `typing.runtime_checkable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](db.md)
- [cognitive_memory.storage.paths](paths.md)

## 5. 被谁使用

- [contract.test_storage_provider_boundary](../../../tests/contract/test_storage_provider_boundary.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_storage_provider_boundary](../../../tests/contract/test_storage_provider_boundary.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_node_config](../../../tests/unit/test_node_config.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/storage/provider.py`](../../../../../service/src/cognitive_memory/storage/provider.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
