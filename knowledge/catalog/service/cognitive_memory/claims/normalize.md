# cognitive_memory.claims.normalize

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/normalize.py`](../../../../../service/src/cognitive_memory/claims/normalize.py) · 160 行 · hash `0f4b3e77926f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/normalize.md` |
| 源码路径 | `service/src/cognitive_memory/claims/normalize.py` |
| 模块 | `cognitive_memory.claims.normalize` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 160 |

## 2. 职责

Deterministic Claim AST normalization (no LLM).

Same input + same AST version ⇒ same normalized form and hash.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_WS` | constant | 28 | `_WS = re.compile('\\s+')`  |
| `NORMALIZATION_VERSION` | constant | 29 | `NORMALIZATION_VERSION = 'claim.normalize.v2'`  |
| `_canon_text` | function | 32 | `def _canon_text(value: str) -> str`  |
| `_canon_subject` | function | 39 | `def _canon_subject(subject: str) -> str`  |
| `_canon_argument` | function | 51 | `def _canon_argument(value: str) -> str`  |
| `_canon_predicate` | function | 71 | `def _canon_predicate(pred: str) -> str`  |
| `_canon_interval` | function | 91 | `def _canon_interval(interval: TemporalInterval) -> dict[str, Any]`  |
| `_normalize_node` | function | 99 | `def _normalize_node(node: ClaimNode) -> dict[str, Any]`  |
| `normalize_scope` | function | 132 | `def normalize_scope(scope: dict[str, Any] \| None) -> dict[str, Any]`  |
| `normalize_ast` | function | 147 | `def normalize_ast(ast: ClaimAST) -> dict[str, Any]` Return canonical dict used for identity / hashing. |
| `normalized_hash` | function | 157 | `def normalized_hash(ast: ClaimAST) -> str`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.AST_VERSION`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.ClaimNode`
- `cognitive_memory.claims.ast.Conditional`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Temporal`
- `cognitive_memory.claims.ast.TemporalInterval`
- `cognitive_memory.claims.ast.Unresolved`
- `decimal`
- `decimal.Decimal`
- `hashlib`
- `json`
- `re`
- `typing`
- `typing.Any`
- `unicodedata`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](ast.md)

## 5. 被谁使用

- [cognitive_memory.claims](__init__.md)
- [cognitive_memory.claims.parser](parser.md)
- [cognitive_memory.claims.store](store.md)
- [cognitive_memory.judgment.relations](../judgment/relations.md)
- [cognitive_memory.migration.claim_dry_run](../migration/claim_dry_run.md)
- [cognitive_memory.migration_spike.runner](../migration_spike/runner.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/normalize.py`](../../../../../service/src/cognitive_memory/claims/normalize.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
