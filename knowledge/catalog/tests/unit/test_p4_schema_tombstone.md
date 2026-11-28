# unit.test_p4_schema_tombstone

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p4_schema_tombstone.py`](../../../../service/tests/unit/test_p4_schema_tombstone.py) · 110 行 · hash `4cce42d52b17`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p4_schema_tombstone.md` |
| 源码路径 | `service/tests/unit/test_p4_schema_tombstone.py` |
| 模块 | `unit.test_p4_schema_tombstone` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 110 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SchemaTmsImpactTests` | class | 18 | `class SchemaTmsImpactTests`  |
| `SchemaTmsImpactTests.setUp` | method | 19 | `def setUp(self) -> None`  |
| `SchemaTmsImpactTests.tearDown` | method | 24 | `def tearDown(self) -> None`  |
| `SchemaTmsImpactTests.test_analyze_impact_uses_tms` | method | 28 | `def test_analyze_impact_uses_tms(self) -> None`  |
| `TombstoneCascadeTests` | class | 66 | `class TombstoneCascadeTests`  |
| `TombstoneCascadeTests.setUp` | method | 67 | `def setUp(self) -> None`  |
| `TombstoneCascadeTests.tearDown` | method | 74 | `def tearDown(self) -> None`  |
| `TombstoneCascadeTests.test_forget_cascades_claim_and_evidence` | method | 78 | `def test_forget_cascades_claim_and_evidence(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.metacognition`
- `cognitive_memory.cognition.metacognition.analyze_impact`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.BeliefStatus`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.metacognition](../../service/cognitive_memory/cognition/metacognition.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.tms.models](../../service/cognitive_memory/tms/models.md)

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

直接打开 [`service/tests/unit/test_p4_schema_tombstone.py`](../../../../service/tests/unit/test_p4_schema_tombstone.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
