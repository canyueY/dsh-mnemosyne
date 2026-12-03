# Agent 分析手册

> 目标：让任何 Agent 都能从“一个现象/一个文件/一个 API”出发，定位 MNE 链路的上下游、契约、测试与风险。

## 1. 先建立链路坐标

```text
入口（DSH tool / REST / MCP / 桌宠）
  → 适配层
  → API/路由
  → MemoryService
  → domain / retrieval / cognition / governance
  → storage / events / jobs
  → Bank + runtime
```

任何问题先回答：**入口在哪、状态在哪、数据在哪、谁能写。**

## 2. 用图书馆查

### CLI

```powershell
.venv\Scripts\python.exe knowledge/library/cli.py search "检索 planner"
.venv\Scripts\python.exe knowledge/library/cli.py show catalog/service/cognitive_memory/retrieval/planner.md
.venv\Scripts\python.exe knowledge/library/cli.py analyze catalog/service/cognitive_memory/core/service.md
.venv\Scripts\python.exe knowledge/library/cli.py graph catalog/service/cognitive_memory/core/service.md --depth 2
.venv\Scripts\python.exe knowledge/library/cli.py chain catalog/service/cognitive_memory/core/service.md catalog/service/cognitive_memory/storage/db.md
.venv\Scripts\python.exe knowledge/library/cli.py books
```

### REST

```text
GET /api/search?q=检索&limit=10
GET /api/docs/{path}
GET /api/analyze?path=catalog/service/.../service.md
GET /api/graph?path=...&depth=2
GET /api/books
GET /api/stats
```

### MCP

把 `knowledge/library/mcp_server.py` 配成 stdio MCP，工具：

```text
mne_search
mne_get_doc
mne_analyze
mne_graph
mne_books
mne_stats
```

## 3. 标准分析流程

### A. 从现象到入口

1. 错误发生在 DSH 工具、REST、MCP 还是桌宠？
2. 对应 `src/tool-spec.js` / `api/app.py` / `mcp/server.py` / `pet.py`；
3. 查该入口组件页的“契约事实”和“依赖”。

### B. 从入口到核心

1. `analyze` 入口文件，得到 dependencies；
2. 沿 `MemoryService` → domain → storage 走；
3. 查 `graph --depth 2` 找上游调用方与下游依赖；
4. 不要只看单文件。

### C. 契约核对

- API 路由、参数、错误码；
- 工具 input/output schema；
- DB 表/列/迁移；
- 配置键与优先级；
- 身份/权限/可见性；
- 事件/任务幂等。

### D. 测试与实验

1. 找到 `tested_by` 边；
2. 没有测试就先写最小回归；
3. 使用临时 Bank/临时目录；
4. 记录“已验证/未验证”。

## 4. 典型链路

| 链路 | 起点 | 关键节点 | 终点 |
| --- | --- | --- | --- |
| 写入 | `memory_observe` | ingestion → evidence → candidate → storage | `memory_versions` |
| 检索 | `memory_search` | planner → scoring → fusion → budget | context |
| 回答选择 | `memory_select_answer` | answer_selection → versions | 当前/历史答案 |
| 纠错 | `memory_feedback` | attributed_feedback → change | version/tombstone |
| 冷启动 | DSH plugin | apply → Node spawn → health | tools ready |
| 桌宠 | `/chat` | DSH session → cell → body tools | body 2856x |
| 迁移 | install/migrate | staging → compat gate | 新 Bank/回滚 |

## 5. 分析输出模板

```text
结论：
证据：
链路（入口→核心→存储）：
契约变化：
失败路径：
测试覆盖：
未验证项：
建议下一步：
```

## 6. 禁区

- 不把推断标签/情绪权重/撤销时间与冷启动、传输修复混在一起；
- 不删除真实 Bank；
- 不停止用户 DSH；
- 不把 Roadmap 写成已实现；
- 不用“看起来合理”代替证据。

## 7. 图书馆自身

- 生成器：`knowledge/library/build.py`
- API/UI：`knowledge/library/server.py`、`ui.html`
- CLI：`knowledge/library/cli.py`
- MCP：`knowledge/library/mcp_server.py`
- 数据：`knowledge/library.db`
- 文档源：`knowledge/catalog/`、`knowledge/books/`、`knowledge/resources/`

修改产品代码后重新运行 `build.py`，不要让索引和源码漂移。

操作 Amadeus 管理后台或 Mnemosyne Workspace 时，先读 [工作区与管理后台指导教程](10-工作区与管理后台教程.md)。不要把虚拟库或演示 overlay 当成 Memory Bank。
