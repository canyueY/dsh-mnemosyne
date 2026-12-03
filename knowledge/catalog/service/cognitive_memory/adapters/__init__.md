# cognitive_memory.adapters

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/adapters/__init__.py`](../../../../../service/src/cognitive_memory/adapters/__init__.py) · 7 行 · hash `1716e568d55f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/adapters/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/adapters/__init__.py` |
| 模块 | `cognitive_memory.adapters` |
| 分类 | `service/adapters` |
| 文档类型 | `service` |
| 行数 | 7 |

## 2. 职责

Host / importer adapters — 一律经 Service Contract / HTTP，禁止直连 SQLite。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.adapters.dsh_http`
- `cognitive_memory.adapters.dsh_http.DshHttpAdapter`
- `cognitive_memory.adapters.dsh_http.FORBIDDEN_IMPORT_PREFIXES`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.adapters.dsh_http](dsh_http.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/adapters/__init__.py`](../../../../../service/src/cognitive_memory/adapters/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
