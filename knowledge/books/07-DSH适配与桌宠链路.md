# DSH 适配与桌宠链路

## 1. DSH 适配层

```text
src/index.js
  ├─ memory_* tools
  ├─ MemoryProcessHost：定位/启动/健康检查 Python Node
  ├─ MemoryClient：REST
  ├─ settings/config-schema：行配置，无 Config 自动表单
  └─ mcp-gateway：可选 MCP
```

关键约束：

- 只 inject `tools`；`config`/`settings` 是可选服务，不能阻塞激活；
- 不访问 `ctx.config`；
- 激活期不调用 `settings.describe()`（rc.5 的 null Config 会崩）；
- 配置优先级：插件行 > 旧文件 > 根配置 > 默认值；
- 进程停止只杀自己启动的 Node。

冷启动完整报告：`docs/DSH-0.2.1-rc.5-冷启动修复报告.md`。

## 2. 工具到 Node

```text
memory_health   → GET  /api/v1/health
memory_search   → POST /api/v1/memories/search
memory_get      → GET  /api/v1/memories/{id}
memory_observe  → POST /api/v1/observations
...
```

失败语义：Node 离线、HTTP 非 2xx、空响应分别返回明确失败；不要伪造空成功。

## 3. 桌宠桥接

```text
DSH Host
  └─ dsh-murasame-pet plugin
       ├─ /dsh-murasame-pet/chat → DSH session
       ├─ data/dsh_body_bridge.json（chat URL + session）
       └─ body_* → http://127.0.0.1:<body port>
```

桌宠侧：

- `pet.py` 启动 body 控制面（默认 28566，占用时自动回退）；
- 成功后写 `data/body_surface.json`（实际端口）；
- DSH `body_*` 工具优先读该文件，不再硬编码端口；
- `_dsh_chat_worker` 对 localhost 使用 `ProxyHandler({})`，避免 VPN/系统代理拦截；
- 中文错误提示不要把原始 `WinError 10061` 直接甩给用户。

当前已知端口占用：`murasame-openai-bridge` 常用 28566，body 会回退到 28567。

## 4. 冷启动检查顺序

1. DSH profile 是否启用 `dsh-mnemosyne` / `dsh-murasame-pet`；
2. `cordis.patch.yml` 行配置是否存在；
3. `data/dsh_body_bridge.json` 的端口是否是当前 DSH；
4. `data/body_surface.json` 是否存在且 `/body/health` 200；
5. Node 的 `runtime/start.log`；
6. `settings.describe()` 是否仍被插件触发（不应）。

## 5. 不变量

- DSH 是大脑；桌宠不自行切云端模型；
- body 控制面只绑 `127.0.0.1`；
- 一个 body 实例一个实际端口，端口变化要通过文件发布；
- 不改 DSH 安装目录；
- 不在桌宠里复制 Mnemosyne 的浅层阈值。

## 6. 继续读

- `src/index.js`、`src/memory-process.js`、`src/tool-spec.js`
- 组件：`catalog/dsh-adapter/`
- 根仓 `docs/BODY_COMPONENT.md`
- [测试、运维与故障分析](08-测试运维与故障分析.md)
