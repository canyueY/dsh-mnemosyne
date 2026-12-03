# contract.test_external_agent

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_external_agent.py`](../../../../service/tests/contract/test_external_agent.py) · 96 行 · hash `2cc3d96da204`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_external_agent.md` |
| 源码路径 | `service/tests/contract/test_external_agent.py` |
| 模块 | `contract.test_external_agent` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 96 |

## 2. 职责

Phase 3 退出：非 DSH 测试 Agent（SDK）完成认证/观察/检索/反馈/撤销。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ExternalAgentInteropTests` | class | 21 | `class ExternalAgentInteropTests`  |
| `ExternalAgentInteropTests.setUp` | method | 22 | `def setUp(self) -> None`  |
| `ExternalAgentInteropTests.tearDown` | method | 32 | `def tearDown(self) -> None`  |
| `ExternalAgentInteropTests.test_unauthorized_rejected` | method | 37 | `def test_unauthorized_rejected(self) -> None`  |
| `ExternalAgentInteropTests.test_standalone_agent_loop` | method | 43 | `def test_standalone_agent_loop(self) -> None`  |
| `ExternalAgentInteropTests.test_component_register_not_authorize` | method | 75 | `def test_component_register_not_authorize(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.components.contract`
- `cognitive_memory.components.contract.ComponentManifest`
- `cognitive_memory.components.contract.ComponentRegistry`
- `cognitive_memory.components.contract.UnauthorizedComponentError`
- `cognitive_memory.sdk`
- `cognitive_memory.sdk.MnemosyneClient`
- `cognitive_memory.sdk.MnemosyneClientError`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.components.contract](../../service/cognitive_memory/components/contract.md)
- [cognitive_memory.sdk](../../service/cognitive_memory/sdk/__init__.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/contract/test_external_agent.py`](../../../../service/tests/contract/test_external_agent.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
