# Mnemosyne 知识库总索引

生成时间：2026-11-04T17:47:53+08:00

- 组件/测试/配置文件文档：**358**
- 既有文档：**207**
- 主题书：**11**

## 主题书

- [Mnemosyne 2.0 总览与阅读路径](books/00-总览与阅读路径.md)
- [架构与边界](books/01-架构与边界.md)
- [记忆生命周期](books/02-记忆生命周期.md)
- [检索与上下文](books/03-检索与上下文.md)
- [认知更新与证据](books/04-认知更新与证据.md)
- [API、工具与 MCP](books/05-API与工具.md)
- [存储与数据模型](books/06-存储与数据模型.md)
- [DSH 适配与桌宠链路](books/07-DSH适配与桌宠链路.md)
- [测试、运维与故障分析](books/08-测试运维与故障分析.md)
- [Agent 分析手册](books/09-Agent分析手册.md)
- [工作区与管理后台指导教程](books/10-工作区与管理后台教程.md)

## 组件分类

| 分类 | 文档数 |
| --- | ---: |
| `config` | 3 |
| `dsh` | 1 |
| `dsh-adapter` | 19 |
| `legacy` | 47 |
| `scripts` | 2 |
| `service` | 182 |
| `service-scripts` | 10 |
| `tests` | 94 |

## 快速入口

- [总览与阅读路径](books/00-总览与阅读路径.md)
- [总体架构](books/01-架构与边界.md)
- [记忆生命周期](books/02-记忆生命周期.md)
- [检索与上下文](books/03-检索与上下文.md)
- [认知更新与证据](books/04-认知更新与证据.md)
- [API / 工具 / MCP](books/05-API与工具.md)
- [存储与数据模型](books/06-存储与数据模型.md)
- [DSH 适配与桌宠链路](books/07-DSH适配与桌宠链路.md)
- [测试、运维与故障分析](books/08-测试运维与故障分析.md)
- [Agent 分析手册](books/09-Agent分析手册.md)
- [工作区与管理后台指导教程](books/10-工作区与管理后台教程.md)
- [全局符号索引](SYMBOLS.md)
- [既有文档索引](resources.md)

## 使用方式

```powershell
.venv\Scripts\python.exe knowledge/library/build.py
.venv\Scripts\python.exe knowledge/library/cli.py search 检索
.venv\Scripts\python.exe knowledge/library/cli.py serve --port 28700
```

浏览器打开 `http://127.0.0.1:28700/`；Agent 使用 REST 或 MCP，见 `knowledge/AGENT_GUIDE.md`。
