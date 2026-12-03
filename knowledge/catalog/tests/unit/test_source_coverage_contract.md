# unit.test_source_coverage_contract

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_source_coverage_contract.py`](../../../../service/tests/unit/test_source_coverage_contract.py) · 264 行 · hash `84c9ef408e4a`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_source_coverage_contract.md` |
| 源码路径 | `service/tests/unit/test_source_coverage_contract.py` |
| 模块 | `unit.test_source_coverage_contract` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 264 |

## 2. 职责

E01 AC01–AC04：SourceRef / Coverage / Bank / 工作区信任契约。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SourceCoverageContractTests` | class | 27 | `class SourceCoverageContractTests`  |
| `SourceCoverageContractTests.setUp` | method | 28 | `def setUp(self) -> None`  |
| `SourceCoverageContractTests.tearDown` | method | 35 | `def tearDown(self) -> None`  |
| `SourceCoverageContractTests.test_ac01` | method | 39 | `def test_ac01(self) -> None` 同源同修订经两个入口导入 → 独立支持数不增加。 |
| `SourceCoverageContractTests.test_ac02` | method | 88 | `def test_ac02(self) -> None` 仅字幕覆盖 → 查询视觉结论不得声称看过画面。 |
| `SourceCoverageContractTests.test_ac03` | method | 123 | `def test_ac03(self) -> None` principal 仅 project-a → 写/读 project-b 被拒且无内容泄漏。 |
| `SourceCoverageContractTests.test_ac04` | method | 174 | `def test_ac04(self) -> None` 未登记工作区：采集/注入/巩固均拒绝；授权后仍不自动 verified。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.consolidate_observation`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.evidence.source_contract`
- `cognitive_memory.evidence.source_contract.coverage_adequacy`
- `cognitive_memory.evidence.source_contract.normalize_coverage`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.PolicyDeniedError`
- `cognitive_memory.governance.workspace`
- `cognitive_memory.governance.workspace.grant_workspace_read`
- `cognitive_memory.identity`
- `cognitive_memory.identity.issue_grant`
- `cognitive_memory.identity.register_agent`
- `cognitive_memory.ingestion`
- `cognitive_memory.ingestion.ingest_observation`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cognition.consolidate](../../service/cognitive_memory/cognition/consolidate.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.evidence.source_contract](../../service/cognitive_memory/evidence/source_contract.md)
- [cognitive_memory.governance.policy](../../service/cognitive_memory/governance/policy.md)
- [cognitive_memory.governance.workspace](../../service/cognitive_memory/governance/workspace.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.ingestion](../../service/cognitive_memory/ingestion/__init__.md)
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

直接打开 [`service/tests/unit/test_source_coverage_contract.py`](../../../../service/tests/unit/test_source_coverage_contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
