# cognitive_memory.judgment.relations

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/judgment/relations.py`](../../../../../service/src/cognitive_memory/judgment/relations.py) · 271 行 · hash `5d6fa95d2c16`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/judgment/relations.md` |
| 源码路径 | `service/src/cognitive_memory/judgment/relations.py` |
| 模块 | `cognitive_memory.judgment.relations` |
| 分类 | `service/judgment` |
| 文档类型 | `service` |
| 行数 | 271 |

## 2. 职责

Claim relation results — same_as / contradicts / qualifies / supports.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_canon_text_loose` | function | 15 | `def _canon_text_loose(value: str) -> str`  |
| `ClaimRelation` | class | 19 | `class ClaimRelation`  |
| `RelationDecision` | class | 28 | `class RelationDecision`  |
| `RelationResult` | class | 34 | `class RelationResult`  |
| `RelationResult._legal_combo` | method | 44 | `def _legal_combo(self) -> 'RelationResult'`  |
| `validate_relation_result` | function | 49 | `def validate_relation_result(decision: RelationDecision, final_relation: ClaimRelation) -> None`  |
| `_accepted` | function | 61 | `def _accepted(rel: ClaimRelation, reasons: list[str], compared: list[str]) -> RelationResult`  |
| `_rejected_unrelated` | function | 71 | `def _rejected_unrelated(candidate: ClaimRelation, reasons: list[str], compared: list[str]) -> RelationResult`  |
| `_abstain` | function | 81 | `def _abstain(candidate: ClaimRelation, reasons: list[str], unresolved: list[str], compared: list[str]) -> RelationResult`  |
| `_unwrap` | function | 92 | `def _unwrap(node: ClaimNode, *, polarity: int=1) -> tuple[ClaimNode \| None, int, list[str]]` Return (core_node, polarity, wrappers). polarity -1 if odd negations. |
| `_atom_signature` | function | 112 | `def _atom_signature(node: ClaimNode \| None) -> dict[str, Any] \| None`  |
| `_OPPOSITE` | constant | 125 | `_OPPOSITE = {('likes', 'dislikes'), ('dislikes', 'likes')}`  |
| `evaluate_same_as` | function | 131 | `def evaluate_same_as(a: ClaimAST, b: ClaimAST) -> RelationResult` Deterministic same_as. No LLM. Semantic similarity is not enough. |
| `evaluate_contradicts` | function | 147 | `def evaluate_contradicts(a: ClaimAST, b: ClaimAST) -> RelationResult`  |
| `evaluate_qualifies` | function | 167 | `def evaluate_qualifies(a: ClaimAST, b: ClaimAST) -> RelationResult` A qualifies B when A is a scoped/temporal/conditional narrowing of B's core. |
| `evaluate_supports` | function | 209 | `def evaluate_supports(a: ClaimAST, b: ClaimAST) -> RelationResult` A supports B when they share core atom and A is not a contradiction/qualification. |
| `evaluate_relation` | function | 236 | `def evaluate_relation(a: ClaimAST, b: ClaimAST) -> RelationResult` Priority: same_as → contradicts → qualifies → supports → unrelated. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.ClaimNode`
- `cognitive_memory.claims.ast.Conditional`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Temporal`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize._canon_predicate`
- `cognitive_memory.claims.normalize.normalize_ast`
- `cognitive_memory.claims.normalize.normalize_scope`
- `enum`
- `enum.Enum`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `pydantic.model_validator`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](../claims/ast.md)
- [cognitive_memory.claims.normalize](../claims/normalize.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.judgment](__init__.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/judgment/relations.py`](../../../../../service/src/cognitive_memory/judgment/relations.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
