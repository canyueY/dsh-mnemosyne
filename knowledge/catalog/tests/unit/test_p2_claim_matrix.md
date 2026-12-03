# unit.test_p2_claim_matrix

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p2_claim_matrix.py`](../../../../service/tests/unit/test_p2_claim_matrix.py) · 224 行 · hash `a5d3232f7607`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p2_claim_matrix.md` |
| 源码路径 | `service/tests/unit/test_p2_claim_matrix.py` |
| 模块 | `unit.test_p2_claim_matrix` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 224 |

## 2. 职责

P2 Claim test matrix — task-book 20 items (S1–S20).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ClaimMatrixTests` | class | 26 | `class ClaimMatrixTests`  |
| `ClaimMatrixTests.setUp` | method | 27 | `def setUp(self) -> None`  |
| `ClaimMatrixTests.tearDown` | method | 33 | `def tearDown(self) -> None`  |
| `ClaimMatrixTests.test_s1_simple_preference` | method | 37 | `def test_s1_simple_preference(self) -> None`  |
| `ClaimMatrixTests.test_s2_negation` | method | 42 | `def test_s2_negation(self) -> None`  |
| `ClaimMatrixTests.test_s3_conditional` | method | 47 | `def test_s3_conditional(self) -> None`  |
| `ClaimMatrixTests.test_s4_same_as` | method | 51 | `def test_s4_same_as(self) -> None`  |
| `ClaimMatrixTests.test_s5_support_evidence` | method | 56 | `def test_s5_support_evidence(self) -> None`  |
| `ClaimMatrixTests.test_s6_counter_then_disputed` | method | 62 | `def test_s6_counter_then_disputed(self) -> None`  |
| `ClaimMatrixTests.test_s7_verified_gate` | method | 70 | `def test_s7_verified_gate(self) -> None`  |
| `ClaimMatrixTests.test_s8_unresolved` | method | 76 | `def test_s8_unresolved(self) -> None`  |
| `ClaimMatrixTests.test_s9_no_silent_verified` | method | 80 | `def test_s9_no_silent_verified(self) -> None`  |
| `ClaimMatrixTests.test_s10_visibility_cross_bank` | method | 85 | `def test_s10_visibility_cross_bank(self) -> None`  |
| `ClaimMatrixTests.test_s11_visibility_same_bank` | method | 93 | `def test_s11_visibility_same_bank(self) -> None`  |
| `ClaimMatrixTests.test_s12_evidence_invisible_partial` | method | 102 | `def test_s12_evidence_invisible_partial(self) -> None`  |
| `ClaimMatrixTests.test_s13_redirect` | method | 113 | `def test_s13_redirect(self) -> None`  |
| `ClaimMatrixTests.test_s14_no_transition_after_redirect` | method | 122 | `def test_s14_no_transition_after_redirect(self) -> None`  |
| `ClaimMatrixTests.test_s15_merge_moves_evidence` | method | 132 | `def test_s15_merge_moves_evidence(self) -> None`  |
| `ClaimMatrixTests.test_s16_split_into_parts` | method | 145 | `def test_s16_split_into_parts(self) -> None`  |
| `ClaimMatrixTests.test_s17_relation_contradicts` | method | 158 | `def test_s17_relation_contradicts(self) -> None`  |
| `ClaimMatrixTests.test_s18_relation_qualifies_and_supports` | method | 173 | `def test_s18_relation_qualifies_and_supports(self) -> None`  |
| `ClaimMatrixTests.test_s19_duplicate_request_idempotent` | method | 189 | `def test_s19_duplicate_request_idempotent(self) -> None`  |
| `ClaimMatrixTests.test_s20_concurrent_propose_stable` | method | 198 | `def test_s20_concurrent_propose_stable(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.judgment.relations`
- `cognitive_memory.judgment.relations.ClaimRelation`
- `cognitive_memory.judgment.relations.RelationDecision`
- `cognitive_memory.judgment.relations.evaluate_contradicts`
- `cognitive_memory.judgment.relations.evaluate_qualifies`
- `cognitive_memory.judgment.relations.evaluate_relation`
- `cognitive_memory.judgment.relations.evaluate_supports`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `concurrent.futures`
- `concurrent.futures.ThreadPoolExecutor`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `threading`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](../../service/cognitive_memory/claims/ast.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.judgment.relations](../../service/cognitive_memory/judgment/relations.md)
- [cognitive_memory.security.context](../../service/cognitive_memory/security/context.md)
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

直接打开 [`service/tests/unit/test_p2_claim_matrix.py`](../../../../service/tests/unit/test_p2_claim_matrix.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
