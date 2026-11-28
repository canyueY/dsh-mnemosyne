# Agent Guide：用 MNE 图书馆分析任意链路

## 1. 目标

给定一个现象、文件、API 或工具，Agent 应能快速得到：

```text
入口 → 适配层 → API → MemoryService → 领域模块 → 存储 → 测试
```

并输出：结论、证据、契约变化、失败路径、测试覆盖、未验证项。

## 2. 首选查询顺序

### 2.1 搜索

REST：

```text
GET http://127.0.0.1:28700/api/search?q=检索&limit=10
```

CLI：

```powershell
.venv\Scripts\python.exe knowledge/library/cli.py search "检索" --limit 10
```

MCP：`mne_search`。

### 2.2 读组件页

```text
GET /api/doc?path=catalog/service/cognitive_memory/retrieval/planner.md
```

页面包含：

- 职责/源文件/行数；
- 公开符号与签名；
- 导入、内部依赖、被依赖；
- API 路由、数据库表、配置键；
- 关联测试；
- 分析检查清单。

### 2.3 链路分析

```text
GET /api/analyze?path=...
GET /api/graph?path=...&depth=2
GET /api/chain?from=...&to=...&depth=6
```

管理后台内嵌入口：`http://127.0.0.1:18989/#/knowledge`；同一套接口前缀改为
`/knowledge/api/*`，例如 `/knowledge/api/search?q=检索`。管理后台直接读取同一份
`knowledge/library.db`，不需要单独启动 28700。

CLI：

```powershell
.venv\Scripts\python.exe knowledge/library/cli.py analyze <path>
.venv\Scripts\python.exe knowledge/library/cli.py graph <path> --depth 2
.venv\Scripts\python.exe knowledge/library/cli.py chain <from> <to> --depth 6
```

MCP：`mne_analyze`、`mne_graph`、`mne_chain`。

## 3. MCP 配置

把下面命令配置成 MCP stdio server：

```json
{
  "mcpServers": {
    "mne-library": {
      "command": "D:/HuaweiMoveData/Users/残月Y/Desktop/桌宠/.venv/Scripts/python.exe",
      "args": [
        "D:/HuaweiMoveData/Users/残月Y/Desktop/桌宠/Mnemosyne项目集/projects/dsh-mnemosyne/knowledge/library/mcp_server.py"
      ]
    }
  }
}
```

不同 Host 的配置字段可能不同；核心是 **command + mcp_server.py 绝对路径**，工作目录设为项目根。

## 4. 标准工作流

1. **定位入口**：DSH 工具 / REST / MCP / 桌宠；
2. **查组件页**：职责、契约事实；
3. **查上下游**：`analyze` + `graph`；
4. **核对契约**：API/工具 schema、DB 表、配置键、权限；
5. **找测试**：`tests` 字段；没有就补最小回归；
6. **安全实验**：临时 Bank/临时目录，绝不碰真实记忆；
7. **输出模板**。

```text
结论：
证据：
链路：
契约变化：
失败路径：
测试覆盖：
未验证项：
建议下一步：
```

## 5. 典型问题

| 问题 | 先查 |
| --- | --- |
| DSH 冷启动失败 | `books/07-DSH适配与桌宠链路.md`、`catalog/dsh-adapter/index.md` |
| memory 工具没注册 | `catalog/dsh-adapter/index.md`、`tool-spec.md` |
| 检索召回不对 | `books/03-检索与上下文.md`、`retrieval/` |
| 记忆被错误更新 | `books/02-记忆生命周期.md`、`cognition/` |
| API 500 | `catalog/service/cognitive_memory/api/app.md`、`core/service.md` |
| 迁移/备份 | `books/06-存储与数据模型.md`、`migration/` |
| 桌宠 body 28566 离线 | `books/07-...`、根仓 `docs/BODY_COMPONENT.md` |
| 管理后台 / Workspace 怎么用 | `books/10-工作区与管理后台教程.md` |
| 任务中心批准执行失败 | `books/10-工作区与管理后台教程.md` 第 7 节（调度任务 ≠ ChangePlan） |
| 虚拟库 vs Memory Bank | `books/10-…` 第 1–2 节 |

## 6. 索引新鲜度

`knowledge/library.db` 的 `meta.generated_at` 是最后构建时间。改代码后：

```powershell
.venv\Scripts\python.exe knowledge/library/build.py
```

若 Agent 看到 catalog 与源码不一致，以源码为准，并重新 build；不要手改生成页。

## 7. 只读边界

图书馆是分析工具，不是写入通道：

- 不提供修改 Memory Bank 的 API；
- 不执行任意代码；
- 不读取 token/真实记忆内容；
- 只索引仓库内 Markdown/源码。
