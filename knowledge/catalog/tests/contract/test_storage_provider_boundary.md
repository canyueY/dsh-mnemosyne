# contract.test_storage_provider_boundary

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_storage_provider_boundary.py`](../../../../service/tests/contract/test_storage_provider_boundary.py) · 95 行 · hash `8c4dd48a7b2e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_storage_provider_boundary.md` |
| 源码路径 | `service/tests/contract/test_storage_provider_boundary.py` |
| 模块 | `contract.test_storage_provider_boundary` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 95 |

## 2. 职责

组件边界：禁止把 sqlite3/Database 当作组件存储面；必须经 StorageProvider。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `StorageProviderBoundaryTests` | class | 17 | `class StorageProviderBoundaryTests`  |
| `StorageProviderBoundaryTests.test_provider_protocol_and_health` | method | 18 | `def test_provider_protocol_and_health(self) -> None`  |
| `StorageProviderBoundaryTests.test_reject_raw_object` | method | 26 | `def test_reject_raw_object(self) -> None`  |
| `StorageProviderBoundaryTests.test_components_package_no_direct_sqlite_connect` | method | 30 | `def test_components_package_no_direct_sqlite_connect(self) -> None` 扫描 components/ 源码：不应出现 sqlite3.connect( 业务直连。 |
| `StorageProviderBoundaryTests.test_adapters_package_no_direct_sqlite` | method | 49 | `def test_adapters_package_no_direct_sqlite(self) -> None`  |
| `StorageProviderBoundaryTests.test_mcp_package_no_direct_sqlite` | method | 53 | `def test_mcp_package_no_direct_sqlite(self) -> None` Y5 可选加厚：MCP 面也不应直连 sqlite / Database。 |
| `StorageProviderBoundaryTests._sqlite_connect_offenders` | method | 62 | `def _sqlite_connect_offenders(root: Path) -> list[str]`  |
| `StorageProviderBoundaryTests._sqlite_import_offenders` | method | 77 | `def _sqlite_import_offenders(root: Path) -> list[str]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `ast`
- `cognitive_memory.storage.provider`
- `cognitive_memory.storage.provider.SqliteStorageProvider`
- `cognitive_memory.storage.provider.assert_component_uses_provider`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.provider](../../service/cognitive_memory/storage/provider.md)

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

直接打开 [`service/tests/contract/test_storage_provider_boundary.py`](../../../../service/tests/contract/test_storage_provider_boundary.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
