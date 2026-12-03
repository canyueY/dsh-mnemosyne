# unit.test_p4_tms

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p4_tms.py`](../../../../service/tests/unit/test_p4_tms.py) · 121 行 · hash `3e2c08ac186d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p4_tms.md` |
| 源码路径 | `service/tests/unit/test_p4_tms.py` |
| 模块 | `unit.test_p4_tms` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 121 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TmsEngineTests` | class | 17 | `class TmsEngineTests`  |
| `TmsEngineTests.test_and_or_support` | method | 18 | `def test_and_or_support(self) -> None`  |
| `TmsEngineTests.test_alternate_justification_keeps_in` | method | 31 | `def test_alternate_justification_keeps_in(self) -> None`  |
| `TmsEngineTests.test_contradict_forces_out` | method | 43 | `def test_contradict_forces_out(self) -> None`  |
| `TmsEngineTests.test_scc_marks_unknown` | method | 52 | `def test_scc_marks_unknown(self) -> None`  |
| `TmsEngineTests.test_budget_exhausted` | method | 61 | `def test_budget_exhausted(self) -> None`  |
| `TmsEngineTests.test_tarjan_components` | method | 72 | `def test_tarjan_components(self) -> None`  |
| `TmsClaimWireTests` | class | 79 | `class TmsClaimWireTests`  |
| `TmsClaimWireTests.setUp` | method | 80 | `def setUp(self) -> None`  |
| `TmsClaimWireTests.tearDown` | method | 87 | `def tearDown(self) -> None`  |
| `TmsClaimWireTests.test_verify_adds_tms_justification` | method | 91 | `def test_verify_adds_tms_justification(self) -> None`  |
| `TmsClaimWireTests.test_dispute_invalidates_belief` | method | 100 | `def test_dispute_invalidates_belief(self) -> None`  |
| `TmsClaimWireTests.test_impact_preview` | method | 108 | `def test_impact_preview(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.judgment.truth_value`
- `cognitive_memory.judgment.truth_value.TruthValue`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tms.engine`
- `cognitive_memory.tms.engine.TruthMaintenanceEngine`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.BeliefStatus`
- `cognitive_memory.tms.scc`
- `cognitive_memory.tms.scc.strongly_connected_components`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `tests.support`
- `tests.support.seed_evidence`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.judgment.truth_value](../../service/cognitive_memory/judgment/truth_value.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.tms.engine](../../service/cognitive_memory/tms/engine.md)
- [cognitive_memory.tms.models](../../service/cognitive_memory/tms/models.md)
- [cognitive_memory.tms.scc](../../service/cognitive_memory/tms/scc.md)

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

直接打开 [`service/tests/unit/test_p4_tms.py`](../../../../service/tests/unit/test_p4_tms.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
