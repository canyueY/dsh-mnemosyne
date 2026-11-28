# cognitive_memory.memory

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/memory/__init__.py`](../../../../../service/src/cognitive_memory/memory/__init__.py) · 24 行 · hash `7ca94427ce72`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/memory/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/memory/__init__.py` |
| 模块 | `cognitive_memory.memory` |
| 分类 | `service/memory` |
| 文档类型 | `service` |
| 行数 | 24 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.BANK_CATALOG`
- `cognitive_memory.memory.banks.DEFAULT_BANK`
- `cognitive_memory.memory.banks.MemoryBankId`
- `cognitive_memory.memory.banks.ensure_default_banks`
- `cognitive_memory.memory.banks.list_banks`
- `cognitive_memory.memory.banks.normalize_bank_id`
- `cognitive_memory.memory.banks.resolve_search_banks`
- `cognitive_memory.memory.contract`
- `cognitive_memory.memory.contract.PUBLIC_OPERATIONS`
- `cognitive_memory.memory.contract.contract_snapshot`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.memory.banks](banks.md)
- [cognitive_memory.memory.contract](contract.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/memory/__init__.py`](../../../../../service/src/cognitive_memory/memory/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
