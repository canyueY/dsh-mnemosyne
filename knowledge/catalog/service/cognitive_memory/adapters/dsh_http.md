# cognitive_memory.adapters.dsh_http

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/adapters/dsh_http.py`](../../../../../service/src/cognitive_memory/adapters/dsh_http.py) · 139 行 · hash `9c4361227375`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/adapters/dsh_http.md` |
| 源码路径 | `service/src/cognitive_memory/adapters/dsh_http.py` |
| 模块 | `cognitive_memory.adapters.dsh_http` |
| 分类 | `service/adapters` |
| 文档类型 | `service` |
| 行数 | 139 |

## 2. 职责

DSH / 大肥鱼 Host Adapter（薄封装）— 仅经 HTTP/SDK 访问 Node。

场景 A 验收锚点：宿主负责编排；记忆权威在 Mnemosyne Node。
禁止：直连 SQLite / 导入 storage.db.Database / 直写 memory.db。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `DshHttpAdapter` | class | 23 | `class DshHttpAdapter` 把 DSH 风格调用映射到 MnemosyneClient（无本地库）。 |
| `DshHttpAdapter.__init__` | method | 26 | `def __init__(self, client: MnemosyneClient)`  |
| `DshHttpAdapter.connect` | method | 30 | `def connect(cls, base_url: str, token: str, *, session: Any=None) -> 'DshHttpAdapter'`  |
| `DshHttpAdapter.health` | method | 33 | `def health(self) -> dict[str, Any]`  |
| `DshHttpAdapter.contract` | method | 36 | `def contract(self) -> dict[str, Any]`  |
| `DshHttpAdapter.observe_dialog` | method | 39 | `def observe_dialog(self, content: str, *, producer: str='dsh-host', agent_id: str='agent:dsh', source_kind: str='dialog', metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `DshHttpAdapter.search` | method | 58 | `def search(self, query: str, *, limit: int=8) -> dict[str, Any]`  |
| `DshHttpAdapter.select_answer` | method | 61 | `def select_answer(self, payload: dict[str, Any]) -> dict[str, Any]` 显式答案选择；故障返回 unavailable 信封（不退回 Top1 事实）。 |
| `DshHttpAdapter.propose_from_host` | method | 110 | `def propose_from_host(self, content: str, *, source_ids: list[str] \| None=None, metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `assert_no_forbidden_imports` | function | 128 | `def assert_no_forbidden_imports(module_globals: dict[str, Any]) -> None` 运行时粗检：模块 globals 不应持有禁导对象名。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.sdk`
- `cognitive_memory.sdk.MnemosyneClient`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.sdk](../sdk/__init__.md)

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [cognitive_memory.adapters](__init__.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/adapters/dsh_http.py`](../../../../../service/src/cognitive_memory/adapters/dsh_http.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
