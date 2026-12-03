# API、工具与 MCP

## 1. 三个入口，一个核心

```text
REST /api/v1/*        → MemoryService
DSH memory_* tools    → REST /api/v1/* → MemoryService
MCP stdio             → MemoryService
```

不要让三个入口各自实现业务逻辑；契约差异应在适配层解决。

## 2. REST

入口：`service/src/cognitive_memory/api/app.py`。
统一前缀由 `create_app(prefix="/api/v1")` 注入。

主要分组：

| 分组 | 代表路由 | 用途 |
| --- | --- | --- |
| 健康 | `/health`、`/healthz`、`/cognition/health/*` | 存活/探针/解释 |
| 记忆 | `/memories/search`、`/memories/{id}`、`POST/PATCH/DELETE /memories` | 检索、读写、版本 |
| 观察 | `POST /observations` | 原始输入 |
| 浅层 | `/shallow/policy`、`/shallow/{id}/select` | 浅层策略 |
| 身份/权限 | `/identities`、`/agents/*` | 主体、授权、审计 |
| 深度操作 | `/agents/act/*` | 受控 Agent 操作 |
| 健康/成本 | `/cognition/health/*`、tracing | 可观测性 |

错误约定：参数错误 4xx，未找到 404，冲突 409；错误体应包含稳定 code，不只一段中文。

## 3. DSH 工具

Schema：`src/tool-spec.js`；注册：`src/index.js`。

| 工具 | 作用 | 是否写 |
| --- | --- | --- |
| `memory_health` | Node/Bank 健康 | 否 |
| `memory_search` | 检索 | 否 |
| `memory_get` | 单条记忆 + 证据/版本 | 否 |
| `memory_context` | 组装上下文 | 否 |
| `memory_select_answer` | 当前/历史答案选择 | 否 |
| `memory_observe` | 写 observation | 是 |
| `memory_propose` | 写 candidate | 是 |
| `memory_feedback` | 反馈归因 | 是 |
| `memory_update` | 更新 | 是 |
| `memory_forget` | 墓碑/遗忘 | 是 |
| `memory_task_status` | 后台任务 | 否 |

工具输出 schema 必须是 0.2.1 支持的 JSON Schema 子集；不要用 `type: json`。

## 4. MCP

`service/src/cognitive_memory/mcp/server.py` 提供 stdio JSON-RPC。适合其他 Agent：

```text
initialize → tools/list → tools/call
```

MCP 与 DSH 工具应共享同一套参数/错误语义；不要在 MCP 端另造字段。

## 5. 新增一个工具

1. 在 `tool-spec.js` 定义 name/description/input/output schema；
2. 在 `index.js` 注册并映射到 REST 路径；
3. 在 `dsh.plugin.json`/文档声明能力；
4. 补契约测试（schema、错误码、只读/写入边界）；
5. 更新本知识库并重新生成索引。

## 6. 鉴权与秘密

- token 只在内存/请求头中使用，不进日志、截图、issue；
- 设置接口对 token 返回 `********`；
- Agent 授权要区分 identity、grant、capability；
- 不把管理 token 发给桌宠或普通 Agent。

## 7. 继续读

- 组件：`catalog/dsh-adapter/`、`catalog/service/cognitive_memory/api/app.md`
- `service/docs/MNEMOSYNE_API_SPEC.md`
- [DSH 适配与桌宠链路](07-DSH适配与桌宠链路.md)
