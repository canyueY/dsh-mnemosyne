# cognitive_memory.mcp.server

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/mcp/server.py`](../../../../../service/src/cognitive_memory/mcp/server.py) · 319 行 · hash `6b8d73dceed3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/mcp/server.md` |
| 源码路径 | `service/src/cognitive_memory/mcp/server.py` |
| 模块 | `cognitive_memory.mcp.server` |
| 分类 | `service/mcp` |
| 文档类型 | `service` |
| 行数 | 319 |

## 2. 职责

MCP stdio 工具入口 — 全部委托 MemoryService（无第二套逻辑）。

写工具须 confirm=true；memory_observe / memory_import_preview 已纳入。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TOOLS` | constant | 27 | `TOOLS = [{'name': 'memory_search', 'description': '搜索相关记忆（FTS5，可降级 LIKE）', 'inputSchema': {'type': 'object', 'properties': {'query': {'type': 'string'}, 'user_id': {'ty`  |
| `_dispatch` | function | 170 | `def _dispatch(service: MemoryService, name: str, args: dict[str, Any]) -> Any`  |
| `run_mcp_stdio` | function | 265 | `def run_mcp_stdio(service: MemoryService) -> None` 极简 MCP JSON-RPC over stdio（服务进程内入口；DSH 宿主优先用 REST 网关）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.ConflictError`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.core.service.NotFoundError`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.FeedbackIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.ingestion`
- `cognitive_memory.ingestion.ingest_observation`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.preview_batch`
- `json`
- `sys`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.ingestion](../ingestion/__init__.md)
- [cognitive_memory.migration.staging](../migration/staging.md)

## 5. 被谁使用

- [cognitive_memory.main](../main.md)
- [unit.test_mcp_observe_preview](../../../tests/unit/test_mcp_observe_preview.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_mcp_observe_preview](../../../tests/unit/test_mcp_observe_preview.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/mcp/server.py`](../../../../../service/src/cognitive_memory/mcp/server.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
