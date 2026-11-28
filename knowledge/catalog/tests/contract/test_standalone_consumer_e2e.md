# contract.test_standalone_consumer_e2e

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_standalone_consumer_e2e.py`](../../../../service/tests/contract/test_standalone_consumer_e2e.py) · 151 行 · hash `a2dcdb6d9a1d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_standalone_consumer_e2e.md` |
| 源码路径 | `service/tests/contract/test_standalone_consumer_e2e.py` |
| 模块 | `contract.test_standalone_consumer_e2e` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 151 |

## 2. 职责

非 DSH 独立 Consumer 契约 E2E：仅 SDK + HTTP，不依赖 Murasame / 桌宠宿主。

覆盖：鉴权、契约、观察/提案/检索/反馈、多 Agent grant 隔离检索、Cutover preview。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `StandaloneConsumerE2ETests` | class | 19 | `class StandaloneConsumerE2ETests`  |
| `StandaloneConsumerE2ETests.setUp` | method | 20 | `def setUp(self) -> None`  |
| `StandaloneConsumerE2ETests.tearDown` | method | 35 | `def tearDown(self) -> None`  |
| `StandaloneConsumerE2ETests.test_sdk_full_loop_without_dsh` | method | 40 | `def test_sdk_full_loop_without_dsh(self) -> None`  |
| `StandaloneConsumerE2ETests.test_agent_token_isolation_via_http` | method | 83 | `def test_agent_token_isolation_via_http(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.sdk`
- `cognitive_memory.sdk.MnemosyneClient`
- `cognitive_memory.sdk.MnemosyneClientError`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `sys`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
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

直接打开 [`service/tests/contract/test_standalone_consumer_e2e.py`](../../../../service/tests/contract/test_standalone_consumer_e2e.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
