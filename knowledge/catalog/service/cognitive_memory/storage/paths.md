# cognitive_memory.storage.paths

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/storage/paths.py`](../../../../../service/src/cognitive_memory/storage/paths.py) · 222 行 · hash `c52a15806336`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/storage/paths.md` |
| 源码路径 | `service/src/cognitive_memory/storage/paths.py` |
| 模块 | `cognitive_memory.storage.paths` |
| 分类 | `service/storage` |
| 文档类型 | `service` |
| 行数 | 222 |

## 2. 职责

数据目录：Mnemosyne 代码仓与「Mnemosyne Memory Bank」记忆库分离。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MEMORY_BANK_NAME` | constant | 13 | `MEMORY_BANK_NAME = 'Mnemosyne Memory Bank'`  |
| `LEGACY_DSH_SEGMENT` | constant | 15 | `LEGACY_DSH_SEGMENT = ('DSH', 'cognitive-memory')`  |
| `memory_bank_display_name` | function | 18 | `def memory_bank_display_name() -> str`  |
| `legacy_dsh_data_root` | function | 22 | `def legacy_dsh_data_root() -> Path`  |
| `default_data_root` | function | 29 | `def default_data_root() -> Path` 权威默认记忆库根目录（≠ 代码仓，≠ DSH\cognitive-memory）。 优先级： 1. ``MNEMOSYNE_MEMORY_BANK`` / ``MNEMOSYNE_DATA_DIR``（新） 2. ``DSH_MEMORY_DATA_DIR``（旧环境变量兼容） 3. ``%LOCALAPPDATA%\… |
| `ensure_layout` | function | 47 | `def ensure_layout(root: Path \| None=None) -> dict[str, Path]`  |
| `legacy_db_present` | function | 79 | `def legacy_db_present(legacy: Path \| None=None) -> bool`  |
| `bank_looks_empty` | function | 84 | `def bank_looks_empty(root: Path \| None=None) -> bool`  |
| `migration_status` | function | 90 | `def migration_status(*, target: Path \| None=None, legacy: Path \| None=None) -> dict` 供 doctor / CLI：是否还需从旧 DSH 路径迁到 Memory Bank。 |
| `copy_memory_bank` | function | 114 | `def copy_memory_bank(source: Path, target: Path, *, overwrite: bool=False) -> dict` 把旧 data_dir 整树复制到新 Memory Bank（不删除源）。 |

### `default_data_root`

权威默认记忆库根目录（≠ 代码仓，≠ DSH\cognitive-memory）。

优先级：
1. ``MNEMOSYNE_MEMORY_BANK`` / ``MNEMOSYNE_DATA_DIR``（新）
2. ``DSH_MEMORY_DATA_DIR``（旧环境变量兼容）
3. ``%LOCALAPPDATA%\Mnemosyne Memory Bank``（或 XDG 等价路径）

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.onboarding`
- `cognitive_memory.onboarding.node_running`
- `os`
- `pathlib`
- `pathlib.Path`
- `shutil`
- `sqlite3`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.onboarding](../onboarding.md)

## 5. 被谁使用

- [mnemosyne_production_backup_signoff](../../../service-scripts/mnemosyne_production_backup_signoff.md)
- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.cli](../cli.md)
- [cognitive_memory.migration.manager](../migration/manager.md)
- [cognitive_memory.node_cli](../node_cli.md)
- [cognitive_memory.onboarding](../onboarding.md)
- [cognitive_memory.storage.provider](provider.md)
- [unit.test_memory_bank_paths](../../../tests/unit/test_memory_bank_paths.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_memory_bank_paths](../../../tests/unit/test_memory_bank_paths.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/storage/paths.py`](../../../../../service/src/cognitive_memory/storage/paths.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
