# legacy.dsh-plugin.service.src.mnemosyne.mcp.server

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/mcp/server.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/mcp/server.py) · 214 行 · hash `76920b7db2c5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/mcp/server.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/mcp/server.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.mcp.server` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 214 |

## 2. 职责

MCP stdio 工具入口 — 全部委托 MemoryService（无第二套逻辑）。

若未安装 mcp SDK，提供最小 JSON-RPC 风格占位，便于契约测试。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TOOLS` | constant | 25 | `TOOLS = [{'name': 'memory_search', 'description': '搜索相关记忆（FTS5，可降级 LIKE）', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'limit': {'type`  |
| `_dispatch` | function | 128 | `def _dispatch(service: MemoryService, name: str, args: dict[str, Any]) -> Any`  |
| `run_mcp_stdio` | function | 176 | `def run_mcp_stdio(service: MemoryService) -> None` 极简 MCP-ish JSON-RPC over stdio（兼容测试；正式可换官方 SDK）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `json`
- `mnemosyne.core.service`
- `mnemosyne.core.service.ConflictError`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.core.service.NotFoundError`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.ContextBuildIn`
- `mnemosyne.domain.models.FeedbackIn`
- `mnemosyne.domain.models.MemoryProposeIn`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryType`
- `mnemosyne.domain.models.MemoryUpdateIn`
- `mnemosyne.domain.models.SearchQuery`
- `sys`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_mcp_observe_preview](../../../../../../../tests/unit/test_mcp_observe_preview.md)
- [unit.test_mem0_inspired_bank_search](../../../../../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_theory_loops](../../../../../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/mcp/server.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/mcp/server.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
