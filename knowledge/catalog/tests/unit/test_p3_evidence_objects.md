# unit.test_p3_evidence_objects

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p3_evidence_objects.py`](../../../../service/tests/unit/test_p3_evidence_objects.py) · 122 行 · hash `bc48a70d5194`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p3_evidence_objects.md` |
| 源码路径 | `service/tests/unit/test_p3_evidence_objects.py` |
| 模块 | `unit.test_p3_evidence_objects` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 122 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `EvidenceObjectTests` | class | 13 | `class EvidenceObjectTests`  |
| `EvidenceObjectTests.setUp` | method | 14 | `def setUp(self) -> None`  |
| `EvidenceObjectTests.tearDown` | method | 21 | `def tearDown(self) -> None`  |
| `EvidenceObjectTests.test_create_partial_never_complete_without_chain_audit` | method | 25 | `def test_create_partial_never_complete_without_chain_audit(self) -> None`  |
| `EvidenceObjectTests.test_no_source_is_unknown` | method | 31 | `def test_no_source_is_unknown(self) -> None`  |
| `EvidenceObjectTests.test_fingerprint_dedupe` | method | 35 | `def test_fingerprint_dedupe(self) -> None`  |
| `EvidenceObjectTests.test_independence_collision` | method | 41 | `def test_independence_collision(self) -> None`  |
| `EvidenceObjectTests.test_claim_attach_materializes_evidence_object` | method | 68 | `def test_claim_attach_materializes_evidence_object(self) -> None`  |
| `EvidenceObjectTests.test_claim_propose_emits_trace` | method | 78 | `def test_claim_propose_emits_trace(self) -> None`  |
| `EvidenceObjectTests.test_legacy_missing_observation_unknown` | method | 83 | `def test_legacy_missing_observation_unknown(self) -> None`  |
| `EvidenceObjectTests.test_verify_blocks_correlated_evidence` | method | 89 | `def test_verify_blocks_correlated_evidence(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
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

直接打开 [`service/tests/unit/test_p3_evidence_objects.py`](../../../../service/tests/unit/test_p3_evidence_objects.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
