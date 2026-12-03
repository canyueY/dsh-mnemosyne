# mcp-gateway

> 自动生成组件文档 · 源文件 [`src/mcp-gateway.js`](../../../src/mcp-gateway.js) · 302 行 · hash `7c1fcb34d771`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/dsh-adapter/mcp-gateway.md` |
| 源码路径 | `src/mcp-gateway.js` |
| 模块 | `mcp-gateway` |
| 分类 | `dsh-adapter` |
| 文档类型 | `component` |
| 行数 | 302 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `listMcpTools` | function | 44 | `function listMcpTools()`  |
| `runStdioServer` | function | 229 | `function runStdioServer(options = {})`  |
| `MCP_PROTOCOL_VERSION` | constant | 14 | `const MCP_PROTOCOL_VERSION`  |
| `MCP_SERVER_NAME` | constant | 15 | `const MCP_SERVER_NAME`  |
| `MCP_TOOL_PREFIX` | constant | 16 | `const MCP_TOOL_PREFIX`  |

## 4. 导入与依赖

原始导入：

- `./memory-client.js`
- `node:readline`
- `node:url`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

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

直接打开 [`src/mcp-gateway.js`](../../../src/mcp-gateway.js)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
