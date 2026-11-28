# contract.test_session_recovery_e2e

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_session_recovery_e2e.py`](../../../../service/tests/contract/test_session_recovery_e2e.py) · 142 行 · hash `ed9db7b460fc`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_session_recovery_e2e.md` |
| 源码路径 | `service/tests/contract/test_session_recovery_e2e.py` |
| 模块 | `contract.test_session_recovery_e2e` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 142 |

## 2. 职责

E06：会话 checkpoint REST/SDK 恢复契约（真实入口）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SessionRecoveryE2ETests` | class | 16 | `class SessionRecoveryE2ETests`  |
| `SessionRecoveryE2ETests.setUp` | method | 17 | `def setUp(self) -> None`  |
| `SessionRecoveryE2ETests.tearDown` | method | 24 | `def tearDown(self) -> None`  |
| `SessionRecoveryE2ETests.test_message_idempotency_and_resume_api` | method | 29 | `def test_message_idempotency_and_resume_api(self) -> None`  |
| `SessionRecoveryE2ETests.test_cross_bank_checkpoint_denied` | method | 87 | `def test_cross_bank_checkpoint_denied(self) -> None`  |
| `SessionRecoveryE2ETests.test_openapi_lists_session_paths` | method | 129 | `def test_openapi_lists_session_paths(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.identity`
- `cognitive_memory.identity.issue_grant`
- `cognitive_memory.identity.register_agent`
- `cognitive_memory.sdk.client`
- `cognitive_memory.sdk.client.MnemosyneClient`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.sdk.client](../../service/cognitive_memory/sdk/client.md)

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

直接打开 [`service/tests/contract/test_session_recovery_e2e.py`](../../../../service/tests/contract/test_session_recovery_e2e.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
