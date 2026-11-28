# unit.test_p2_claim_store

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p2_claim_store.py`](../../../../service/tests/unit/test_p2_claim_store.py) · 97 行 · hash `61c3912e9fc3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p2_claim_store.md` |
| 源码路径 | `service/tests/unit/test_p2_claim_store.py` |
| 模块 | `unit.test_p2_claim_store` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 97 |

## 2. 职责

P2 Claim vertical slice — store / same_as / lifecycle / redirect.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ClaimStoreTests` | class | 15 | `class ClaimStoreTests`  |
| `ClaimStoreTests.setUp` | method | 16 | `def setUp(self) -> None`  |
| `ClaimStoreTests.tearDown` | method | 24 | `def tearDown(self) -> None`  |
| `ClaimStoreTests.test_propose_preference_and_same_as` | method | 28 | `def test_propose_preference_and_same_as(self) -> None`  |
| `ClaimStoreTests.test_support_then_verified_requires_evidence` | method | 39 | `def test_support_then_verified_requires_evidence(self) -> None`  |
| `ClaimStoreTests.test_redirect_supersedes` | method | 55 | `def test_redirect_supersedes(self) -> None`  |
| `ClaimStoreTests.test_unresolved_persisted_without_verified` | method | 68 | `def test_unresolved_persisted_without_verified(self) -> None`  |
| `ClaimStoreTests.test_submit_verified_persists_record` | method | 76 | `def test_submit_verified_persists_record(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `tests.support`
- `tests.support.seed_evidence`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)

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

直接打开 [`service/tests/unit/test_p2_claim_store.py`](../../../../service/tests/unit/test_p2_claim_store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
