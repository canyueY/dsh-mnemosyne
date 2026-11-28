# legacy.dsh-plugin.service.src.mnemosyne.api.app

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/api/app.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/api/app.py) · 121 行 · hash `890b2909afaa`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/api/app.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/api/app.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.api.app` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 121 |

## 2. 职责

FastAPI REST：统一前缀 /api/v1，全部委托 MemoryService。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `create_app` | function | 25 | `def create_app(service: MemoryService, *, access_token: str, api_prefix: str='/api/v1') -> FastAPI`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `fastapi`
- `fastapi.Depends`
- `fastapi.FastAPI`
- `fastapi.HTTPException`
- `fastapi.Header`
- `fastapi.Request`
- `fastapi.Response`
- `fastapi.responses`
- `fastapi.responses.JSONResponse`
- `mnemosyne.core.service`
- `mnemosyne.core.service.ConflictError`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.core.service.NotFoundError`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.ContextBuildIn`
- `mnemosyne.domain.models.FeedbackIn`
- `mnemosyne.domain.models.MemoryProposeIn`
- `mnemosyne.domain.models.MemoryUpdateIn`
- `mnemosyne.domain.models.ObservationIn`
- `mnemosyne.domain.models.SearchQuery`
- `mnemosyne.domain.models.TaskCreateIn`
- `secrets`
- `typing`
- `typing.Any`
- `typing.Callable`
- `uuid`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### API / 工具入口

- `{pref}/health` → `health`（第 67 行）
- `/healthz` → `healthz`（第 72 行）
- `{pref}/memories/search` → `search`（第 76 行）
- `{pref}/memories/{{memory_id}}` → `get_memory`（第 81 行）
- `{pref}/memories` → `propose`（第 89 行）
- `{pref}/memories/{{memory_id}}` → `update`（第 93 行）
- `{pref}/memories/{{memory_id}}` → `forget`（第 97 行）
- `{pref}/observations` → `observations`（第 101 行）
- `{pref}/feedback` → `feedback`（第 105 行）
- `{pref}/contexts/build` → `contexts`（第 109 行）
- `{pref}/tasks` → `create_task`（第 113 行）
- `{pref}/tasks/{{task_id}}` → `get_task`（第 117 行）


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/api/app.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/api/app.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
