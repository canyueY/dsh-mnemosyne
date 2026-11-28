# unit.test_retrieval_quality_ma

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_retrieval_quality_ma.py`](../../../../service/tests/unit/test_retrieval_quality_ma.py) · 285 行 · hash `5d9f146713cd`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_retrieval_quality_ma.md` |
| 源码路径 | `service/tests/unit/test_retrieval_quality_ma.py` |
| 模块 | `unit.test_retrieval_quality_ma` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 285 |

## 2. 职责

mnemosyne-retrieval-quality MA02–MA18（复用既有模块）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `RetrievalQualityMATests` | class | 22 | `class RetrievalQualityMATests`  |
| `RetrievalQualityMATests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `RetrievalQualityMATests.tearDown` | method | 33 | `def tearDown(self) -> None`  |
| `RetrievalQualityMATests._set_validity` | method | 37 | `def _set_validity(self, claim_id: str, *, vf=None, vt=None) -> None`  |
| `RetrievalQualityMATests._propose` | method | 44 | `def _propose(self, text: str) -> dict`  |
| `RetrievalQualityMATests.test_ma02` | method | 50 | `def test_ma02(self) -> None`  |
| `RetrievalQualityMATests.test_ma03` | method | 60 | `def test_ma03(self) -> None`  |
| `RetrievalQualityMATests.test_ma04` | method | 69 | `def test_ma04(self) -> None`  |
| `RetrievalQualityMATests.test_ma05` | method | 84 | `def test_ma05(self) -> None`  |
| `RetrievalQualityMATests.test_ma06` | method | 99 | `def test_ma06(self) -> None`  |
| `RetrievalQualityMATests.test_ma07` | method | 109 | `def test_ma07(self) -> None`  |
| `RetrievalQualityMATests.test_ma08` | method | 117 | `def test_ma08(self) -> None`  |
| `RetrievalQualityMATests.test_ma09` | method | 130 | `def test_ma09(self) -> None`  |
| `RetrievalQualityMATests.test_ma10` | method | 144 | `def test_ma10(self) -> None`  |
| `RetrievalQualityMATests.test_ma11` | method | 153 | `def test_ma11(self) -> None`  |
| `RetrievalQualityMATests.test_ma12` | method | 167 | `def test_ma12(self) -> None`  |
| `RetrievalQualityMATests.test_ma13` | method | 183 | `def test_ma13(self) -> None`  |
| `RetrievalQualityMATests.test_ma14` | method | 193 | `def test_ma14(self) -> None`  |
| `RetrievalQualityMATests.test_ma15` | method | 212 | `def test_ma15(self) -> None`  |
| `RetrievalQualityMATests.test_ma16` | method | 229 | `def test_ma16(self) -> None`  |
| `RetrievalQualityMATests.test_ma17` | method | 240 | `def test_ma17(self) -> None`  |
| `RetrievalQualityMATests.test_ma18` | method | 258 | `def test_ma18(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.answer_selection`
- `cognitive_memory.cognition.answer_selection.AnswerSelectionService`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.consolidate_session`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.retrieval.context_budget`
- `cognitive_memory.retrieval.context_budget.build_context_envelope`
- `cognitive_memory.retrieval.fusion`
- `cognitive_memory.retrieval.fusion.fuse_channels`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.FencingError`
- `cognitive_memory.strategy.fencing.WorkerLeaseManager`
- `cognitive_memory.strategy.watermarks`
- `cognitive_memory.strategy.watermarks.ConsumerWatermarkStore`
- `cognitive_memory.tracing.cost_ledger`
- `cognitive_memory.tracing.cost_ledger.UsageLedger`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.answer_selection](../../service/cognitive_memory/cognition/answer_selection.md)
- [cognitive_memory.cognition.consolidate](../../service/cognitive_memory/cognition/consolidate.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.retrieval.context_budget](../../service/cognitive_memory/retrieval/context_budget.md)
- [cognitive_memory.retrieval.fusion](../../service/cognitive_memory/retrieval/fusion.md)
- [cognitive_memory.strategy.fencing](../../service/cognitive_memory/strategy/fencing.md)
- [cognitive_memory.strategy.watermarks](../../service/cognitive_memory/strategy/watermarks.md)
- [cognitive_memory.tracing.cost_ledger](../../service/cognitive_memory/tracing/cost_ledger.md)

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

直接打开 [`service/tests/unit/test_retrieval_quality_ma.py`](../../../../service/tests/unit/test_retrieval_quality_ma.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
