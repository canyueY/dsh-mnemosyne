# Mnemosyne Knowledge Library

这是 `dsh-mnemosyne` 的可检索知识库与本地图书馆系统。目标不是写一份总览，而是把项目拆成**可搜索、可跳转、可分析上下游**的页面。

## 内容

| 目录 | 内容 |
| --- | --- |
| `catalog/` | 每个源码/测试/配置文件一页，含职责、符号、导入、依赖、被依赖、API/表/配置事实、测试映射、分析清单 |
| `books/` | 11 本主题书，把组件串成架构、生命周期、检索、认知、API、存储、DSH/桌宠、运维、Agent 分析、工作区/管理后台教程 |
| `resources/` | 原项目 207 份设计/审计/工程报告的索引副本 |
| `library/` | SQLite 索引、REST API、CLI、MCP stdio、Web UI |
| `INDEX.md` | 人类入口 |
| `SYMBOLS.md` | 全局函数/类/方法索引 |
| `MANIFEST.json` | 生成时间、数量、数据库统计 |

当前规模（以生成结果为准）：

```text
catalog 页面 358
既有文档 207
主题书 11
符号 2198
依赖/测试边 2298
```

## 一键构建

```powershell
cd Mnemosyne项目集/projects/dsh-mnemosyne
..\..\..\.venv\Scripts\python.exe knowledge/library/build.py
```

如果项目根已有 `.venv`，也可以直接：

```powershell
.venv\Scripts\python.exe knowledge/library/build.py
```

生成器会重新扫描 `service/src`、`service/tests`、`src`、`dsh`、`legacy`、`scripts` 和顶层配置；**不会**扫描 `.venv`、`__pycache__`、`tmp`、`release-dist`。

## 启动图书馆

### 管理后台内嵌（推荐）

Murasame 管理后台已经加入「知识图书馆」入口：

```text
http://127.0.0.1:18989/#/knowledge
http://127.0.0.1:18989/knowledge/
```

管理后台直接读取 `knowledge/library.db`，不需要单独启动 28700；接口位于
`/knowledge/api/*`，与独立图书馆使用同一份 SQLite 索引。

### 独立图书馆

```powershell
.venv\Scripts\python.exe knowledge/library/cli.py serve --port 28700
```

打开 `http://127.0.0.1:28700/`：

- 左侧：主题书 / 组件目录 / 全文搜索；
- 中间：Markdown 阅读器；
- 右侧：依赖、被依赖、测试、契约与分析清单。

## CLI

```powershell
.venv\Scripts\python.exe knowledge/library/cli.py stats
.venv\Scripts\python.exe knowledge/library/cli.py search "检索 planner"
.venv\Scripts\python.exe knowledge/library/cli.py show catalog/service/cognitive_memory/retrieval/planner.md
.venv\Scripts\python.exe knowledge/library/cli.py analyze catalog/service/cognitive_memory/core/service.md
.venv\Scripts\python.exe knowledge/library/cli.py graph catalog/service/cognitive_memory/core/service.md --depth 2
.venv\Scripts\python.exe knowledge/library/cli.py books
.venv\Scripts\python.exe knowledge/library/cli.py symbols build_retrieval
```

## REST

```text
GET /api/health
GET /api/stats
GET /api/search?q=检索&limit=20&kind=service
GET /api/docs?kind=service&limit=50
GET /api/doc?path=catalog/service/.../planner.md
GET /api/read?path=...            # 原始 Markdown
GET /api/symbols?q=planner
GET /api/graph?path=...&depth=2
GET /api/chain?from=...&to=...&depth=6
GET /api/analyze?path=...
GET /api/books
GET /api/categories
```

所有接口只读；重新索引走 CLI `build`，避免运行中写库。

## MCP

```powershell
.venv\Scripts\python.exe knowledge/library/mcp_server.py
```

工具：`mne_search`、`mne_get_doc`、`mne_analyze`、`mne_graph`、`mne_chain`、`mne_books`、`mne_stats`。
详细配置和 Agent 工作流见 [AGENT_GUIDE.md](AGENT_GUIDE.md)。

## 事实边界

- Markdown 是源；`library.db` 是可重建索引。
- 自动生成的 catalog 不替代源码；修改代码后必须重新 build。
- 现有工程报告是历史材料，不代表当前实现；以当前源码/测试为准。
- 资源副本保留原文，少量历史文档的旧相对链接可能指向已归档文件；正文仍可全文检索。
- 不改真实 Memory Bank、不把 token 写入知识库。
