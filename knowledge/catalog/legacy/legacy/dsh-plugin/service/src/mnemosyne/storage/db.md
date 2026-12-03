# legacy.dsh-plugin.service.src.mnemosyne.storage.db

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/storage/db.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/db.py) · 58 行 · hash `6aedbec8659e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/storage/db.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/storage/db.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.storage.db` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 58 |

## 2. 职责

SQLite 连接与事务辅助（单连接 + 锁，便于 Windows 下干净关闭）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `Database` | class | 15 | `class Database`  |
| `Database.__init__` | method | 16 | `def __init__(self, path: Path)`  |
| `Database.connect` | method | 23 | `def connect(self) -> sqlite3.Connection`  |
| `Database.ensure_schema` | method | 32 | `def ensure_schema(self) -> list[str]`  |
| `Database.close` | method | 40 | `def close(self) -> None`  |
| `Database.transaction` | method | 49 | `def transaction(self) -> Iterator[sqlite3.Connection]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `contextlib`
- `contextlib.contextmanager`
- `legacy.dsh-plugin.service.src.mnemosyne.storage.migrations`
- `legacy.dsh-plugin.service.src.mnemosyne.storage.migrations.apply_migrations`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `threading`
- `typing`
- `typing.Iterator`

内部依赖（可在知识库中跳转）：

- [legacy.dsh-plugin.service.src.mnemosyne.storage.migrations](migrations.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/storage/db.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/storage/db.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
