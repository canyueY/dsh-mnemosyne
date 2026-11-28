# cognitive.test_golden_samples

> 自动生成组件文档 · 源文件 [`service/tests/cognitive/test_golden_samples.py`](../../../../service/tests/cognitive/test_golden_samples.py) · 149 行 · hash `145ee4b5b40b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/cognitive/test_golden_samples.md` |
| 源码路径 | `service/tests/cognitive/test_golden_samples.py` |
| 模块 | `cognitive.test_golden_samples` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 149 |

## 2. 职责

E2.1 黄金样本 + E2.2 冲突保留 + E2.3 晋升显式 + E2.5 Gate LOCKED。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `FIXTURE` | constant | 28 | `FIXTURE = Path(__file__).parent / 'fixtures' / 'golden_samples.json'`  |
| `_load_samples` | function | 31 | `def _load_samples() -> list[dict]`  |
| `GoldenSampleTests` | class | 36 | `class GoldenSampleTests`  |
| `GoldenSampleTests.setUp` | method | 37 | `def setUp(self) -> None`  |
| `GoldenSampleTests.tearDown` | method | 45 | `def tearDown(self) -> None`  |
| `GoldenSampleTests._ingest_propose` | method | 49 | `def _ingest_propose(self, obs_spec: dict, prop_spec: dict)`  |
| `GoldenSampleTests.test_fixture_kinds_present` | method | 69 | `def test_fixture_kinds_present(self) -> None`  |
| `GoldenSampleTests.test_fact_and_unknown_and_external` | method | 75 | `def test_fact_and_unknown_and_external(self) -> None`  |
| `GoldenSampleTests.test_inference_coerced_without_sources_and_no_silent_promote` | method | 97 | `def test_inference_coerced_without_sources_and_no_silent_promote(self) -> None`  |
| `GoldenSampleTests.test_conflict_both_retained_and_searchable` | method | 121 | `def test_conflict_both_retained_and_searchable(self) -> None`  |
| `GoldenSampleTests.test_promotion_rules_documented_and_gate_locked` | method | 137 | `def test_promotion_rules_documented_and_gate_locked(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.conflict`
- `cognitive_memory.cognition.conflict.list_conflicts`
- `cognitive_memory.cognition.conflict.record_conflict`
- `cognitive_memory.cognition.promote`
- `cognitive_memory.cognition.promote.PROMOTION_RULES`
- `cognitive_memory.cognition.promote.evaluate_promotion`
- `cognitive_memory.cognition.promote.maybe_promote`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.list_capabilities`
- `cognitive_memory.identity`
- `cognitive_memory.identity.ensure_default_principals`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.ensure_default_banks`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `json`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.conflict](../../service/cognitive_memory/cognition/conflict.md)
- [cognitive_memory.cognition.promote](../../service/cognitive_memory/cognition/promote.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.memory.banks](../../service/cognitive_memory/memory/banks.md)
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

直接打开 [`service/tests/cognitive/test_golden_samples.py`](../../../../service/tests/cognitive/test_golden_samples.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
