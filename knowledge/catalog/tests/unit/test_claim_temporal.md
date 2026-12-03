# unit.test_claim_temporal

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_claim_temporal.py`](../../../../service/tests/unit/test_claim_temporal.py) · 193 行 · hash `beabdea20cf9`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_claim_temporal.md` |
| 源码路径 | `service/tests/unit/test_claim_temporal.py` |
| 模块 | `unit.test_claim_temporal` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 193 |

## 2. 职责

Judgment supersession / retraction / expiry temporal traceability.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ClaimTemporalTests` | class | 15 | `class ClaimTemporalTests`  |
| `ClaimTemporalTests.setUp` | method | 16 | `def setUp(self) -> None`  |
| `ClaimTemporalTests.tearDown` | method | 23 | `def tearDown(self) -> None`  |
| `ClaimTemporalTests._claim` | method | 27 | `def _claim(self, text: str, **kwargs)`  |
| `ClaimTemporalTests.test_supersede_preserves_old_and_sets_temporal_decision` | method | 30 | `def test_supersede_preserves_old_and_sets_temporal_decision(self) -> None`  |
| `ClaimTemporalTests.test_retract_without_replacement` | method | 60 | `def test_retract_without_replacement(self) -> None`  |
| `ClaimTemporalTests.test_expire_is_not_retraction` | method | 79 | `def test_expire_is_not_retraction(self) -> None`  |
| `ClaimTemporalTests.test_verified_sets_last_confirmed` | method | 92 | `def test_verified_sets_last_confirmed(self) -> None`  |
| `ClaimTemporalTests.test_invalid_replacement_does_not_mutate` | method | 105 | `def test_invalid_replacement_does_not_mutate(self) -> None`  |
| `ClaimTemporalApiTests` | class | 118 | `class ClaimTemporalApiTests`  |
| `ClaimTemporalApiTests.setUp` | method | 119 | `def setUp(self) -> None`  |
| `ClaimTemporalApiTests.tearDown` | method | 128 | `def tearDown(self) -> None`  |
| `ClaimTemporalApiTests.test_supersede_and_decisions_api` | method | 132 | `def test_supersede_and_decisions_api(self) -> None`  |
| `ClaimTemporalApiTests.test_retract_api` | method | 171 | `def test_retract_api(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `tests.support`
- `tests.support.seed_evidence`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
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

直接打开 [`service/tests/unit/test_claim_temporal.py`](../../../../service/tests/unit/test_claim_temporal.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
