# legacy.dsh-plugin.service.src.mnemosyne.storage.paths

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/storage/paths.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/paths.py) · 43 行 · hash `7a5db30a93f2`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/storage/paths.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/storage/paths.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.storage.paths` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 43 |

## 2. 职责

Windows / 跨平台数据目录。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `default_data_root` | function | 10 | `def default_data_root() -> Path`  |
| `ensure_layout` | function | 28 | `def ensure_layout(root: Path \| None=None) -> dict[str, Path]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `os`
- `pathlib`
- `pathlib.Path`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_openapi_contract](../../../../../../../tests/contract/test_openapi_contract.md)
- [contract.test_session_recovery_e2e](../../../../../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_memory_bank_paths](../../../../../../../tests/unit/test_memory_bank_paths.md)
- [unit.test_upgrade_compatibility](../../../../../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/storage/paths.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/paths.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
