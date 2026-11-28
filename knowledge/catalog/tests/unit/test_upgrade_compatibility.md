# unit.test_upgrade_compatibility

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_upgrade_compatibility.py`](../../../../service/tests/unit/test_upgrade_compatibility.py) · 65 行 · hash `2d336508eabc`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_upgrade_compatibility.md` |
| 源码路径 | `service/tests/unit/test_upgrade_compatibility.py` |
| 模块 | `unit.test_upgrade_compatibility` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 65 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `test_foundation_database_upgrades_with_backup_and_preserves_rows` | function | 7 | `def test_foundation_database_upgrades_with_backup_and_preserves_rows(tmp_path)`  |
| `test_machine_manifest_is_valid_and_source_is_local` | function | 36 | `def test_machine_manifest_is_valid_and_source_is_local()`  |
| `test_bank_copy_snapshots_wal_and_does_not_transfer_live_runtime` | function | 43 | `def test_bank_copy_snapshots_wal_and_does_not_transfer_live_runtime(tmp_path)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.onboarding`
- `cognitive_memory.onboarding.BootstrapManifest`
- `cognitive_memory.onboarding.manifest`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.migrations`
- `cognitive_memory.storage.migrations.MIGRATIONS`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.copy_memory_bank`
- `cognitive_memory.storage.paths.ensure_layout`
- `sqlite3`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.onboarding](../../service/cognitive_memory/onboarding.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.storage.migrations](../../service/cognitive_memory/storage/migrations.md)
- [cognitive_memory.storage.paths](../../service/cognitive_memory/storage/paths.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 数据库表

- `fixture`
- `schema_migrations`


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_upgrade_compatibility.py`](../../../../service/tests/unit/test_upgrade_compatibility.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
