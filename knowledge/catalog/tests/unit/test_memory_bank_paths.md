# unit.test_memory_bank_paths

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_memory_bank_paths.py`](../../../../service/tests/unit/test_memory_bank_paths.py) · 70 行 · hash `91de556f16f7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_memory_bank_paths.md` |
| 源码路径 | `service/tests/unit/test_memory_bank_paths.py` |
| 模块 | `unit.test_memory_bank_paths` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 70 |

## 2. 职责

Mnemosyne Memory Bank 默认路径与旧 DSH 路径隔离。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MemoryBankPathsTests` | class | 23 | `class MemoryBankPathsTests`  |
| `MemoryBankPathsTests.test_default_is_named_memory_bank_not_dsh` | method | 24 | `def test_default_is_named_memory_bank_not_dsh(self) -> None`  |
| `MemoryBankPathsTests.test_env_override_priority` | method | 35 | `def test_env_override_priority(self) -> None`  |
| `MemoryBankPathsTests.test_copy_legacy_to_bank` | method | 48 | `def test_copy_legacy_to_bank(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.MEMORY_BANK_NAME`
- `cognitive_memory.storage.paths.copy_memory_bank`
- `cognitive_memory.storage.paths.default_data_root`
- `cognitive_memory.storage.paths.ensure_layout`
- `cognitive_memory.storage.paths.legacy_dsh_data_root`
- `cognitive_memory.storage.paths.migration_status`
- `os`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `tempfile`
- `unittest`
- `unittest.mock`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.paths](../../service/cognitive_memory/storage/paths.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 数据库表

- `fixture`


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_memory_bank_paths.py`](../../../../service/tests/unit/test_memory_bank_paths.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
