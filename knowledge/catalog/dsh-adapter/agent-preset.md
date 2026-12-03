# agent-preset

> 自动生成组件文档 · 源文件 [`src/agent-preset.js`](../../../src/agent-preset.js) · 287 行 · hash `ba58d83eaf43`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/dsh-adapter/agent-preset.md` |
| 源码路径 | `src/agent-preset.js` |
| 模块 | `agent-preset` |
| 分类 | `dsh-adapter` |
| 文档类型 | `component` |
| 行数 | 287 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `loadMnemosynePreset` | function | 97 | `function loadMnemosynePreset()`  |
| `mnemosynePresetDescriptor` | function | 107 | `function mnemosynePresetDescriptor(preset = null)`  |
| `registerMnemosynePreset` | function | 127 | `function registerMnemosynePreset(registry, preset = null)`  |
| `listAgentPresets` | function | 145 | `function listAgentPresets(host = null)`  |
| `createSessionWithPreset` | function | 162 | `function createSessionWithPreset(presetId, hostOrOpts = null, maybeOpts = {})`  |
| `createInProcessPresetHost` | function | 220 | `function createInProcessPresetHost()`  |
| `authorizePresetTool` | function | 256 | `function authorizePresetTool(toolName, preset = null)`  |
| `PRESET_PATH` | constant | 10 | `const PRESET_PATH`  |
| `PRESET_ID` | constant | 11 | `const PRESET_ID`  |
| `PRESET_INSERT_ID` | constant | 12 | `const PRESET_INSERT_ID`  |

## 4. 导入与依赖

原始导入：

- `node:fs`
- `node:path`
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

直接打开 [`src/agent-preset.js`](../../../src/agent-preset.js)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
