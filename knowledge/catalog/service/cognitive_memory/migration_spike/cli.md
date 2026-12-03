# cognitive_memory.migration_spike.cli

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration_spike/cli.py`](../../../../../service/src/cognitive_memory/migration_spike/cli.py) · 71 行 · hash `4af9941ab9a0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration_spike/cli.md` |
| 源码路径 | `service/src/cognitive_memory/migration_spike/cli.py` |
| 模块 | `cognitive_memory.migration_spike.cli` |
| 分类 | `service/migration_spike` |
| 文档类型 | `service` |
| 行数 | 71 |

## 2. 职责

CLI: python -m cognitive_memory.migration_spike.cli --db ... --out ...

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `main` | function | 14 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.migration_spike.runner`
- `cognitive_memory.migration_spike.runner.run_spike`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `sys`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration_spike.runner](runner.md)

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

直接打开 [`service/src/cognitive_memory/migration_spike/cli.py`](../../../../../service/src/cognitive_memory/migration_spike/cli.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
