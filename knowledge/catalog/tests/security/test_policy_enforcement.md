# security.test_policy_enforcement

> 自动生成组件文档 · 源文件 [`service/tests/security/test_policy_enforcement.py`](../../../../service/tests/security/test_policy_enforcement.py) · 150 行 · hash `dcbe844df747`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/security/test_policy_enforcement.md` |
| 源码路径 | `service/tests/security/test_policy_enforcement.py` |
| 模块 | `security.test_policy_enforcement` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 150 |

## 2. 职责

轻量 Security / Retention 套件：allow_* 与 retention 必须真正拒绝。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `PolicyUnitTests` | class | 22 | `class PolicyUnitTests`  |
| `PolicyUnitTests.test_defaults` | method | 23 | `def test_defaults(self) -> None`  |
| `PolicyUnitTests.test_store_denied` | method | 29 | `def test_store_denied(self) -> None`  |
| `PolicyUnitTests.test_forward_default_denied` | method | 34 | `def test_forward_default_denied(self) -> None`  |
| `PolicyUnitTests.test_train_denied` | method | 39 | `def test_train_denied(self) -> None`  |
| `PolicyUnitTests.test_retention_blocks_forward` | method | 43 | `def test_retention_blocks_forward(self) -> None`  |
| `PolicyHttpSecurityTests` | class | 50 | `class PolicyHttpSecurityTests`  |
| `PolicyHttpSecurityTests.setUp` | method | 51 | `def setUp(self) -> None`  |
| `PolicyHttpSecurityTests.tearDown` | method | 57 | `def tearDown(self) -> None`  |
| `PolicyHttpSecurityTests.test_propose_allow_store_false_403` | method | 61 | `def test_propose_allow_store_false_403(self) -> None`  |
| `PolicyHttpSecurityTests.test_export_skips_non_forwardable` | method | 75 | `def test_export_skips_non_forwardable(self) -> None`  |
| `PolicyHttpSecurityTests.test_rl_train_denied_without_allow_train` | method | 110 | `def test_rl_train_denied_without_allow_train(self) -> None`  |
| `PolicyHttpSecurityTests.test_unauthorized_read` | method | 115 | `def test_unauthorized_read(self) -> None`  |
| `PolicyHttpSecurityTests.test_agent_bank_isolation` | method | 119 | `def test_agent_bank_isolation(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.PolicyDeniedError`
- `cognitive_memory.governance.policy.assert_allow_forward`
- `cognitive_memory.governance.policy.assert_allow_store`
- `cognitive_memory.governance.policy.assert_allow_train`
- `cognitive_memory.governance.policy.extract_policy`
- `cognitive_memory.identity`
- `cognitive_memory.identity.issue_grant`
- `cognitive_memory.identity.register_agent`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.governance.policy](../../service/cognitive_memory/governance/policy.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)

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

直接打开 [`service/tests/security/test_policy_enforcement.py`](../../../../service/tests/security/test_policy_enforcement.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
