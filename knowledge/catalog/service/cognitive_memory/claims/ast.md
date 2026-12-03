# cognitive_memory.claims.ast

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/ast.py`](../../../../../service/src/cognitive_memory/claims/ast.py) · 86 行 · hash `3b53fbc2095e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/ast.md` |
| 源码路径 | `service/src/cognitive_memory/claims/ast.py` |
| 模块 | `cognitive_memory.claims.ast` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 86 |

## 2. 职责

Claim AST v1 — deterministic, JSON-serializable structures.

Supported shapes (P2 scope starts here; P0.5 prototypes the same):

    Atom | Negation | Temporal | Conditional | Unresolved

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AST_VERSION` | constant | 15 | `AST_VERSION = 'claim.ast.v1'`  |
| `TemporalInterval` | class | 18 | `class TemporalInterval` Half-open interval [start, end). ISO-8601 strings or empty. |
| `TemporalInterval.model_post_init` | method | 24 | `def model_post_init(self, __context: Any) -> None`  |
| `Atom` | class | 32 | `class Atom`  |
| `Negation` | class | 40 | `class Negation`  |
| `Temporal` | class | 45 | `class Temporal`  |
| `Conditional` | class | 51 | `class Conditional`  |
| `Unresolved` | class | 57 | `class Unresolved`  |
| `ClaimAST` | class | 68 | `class ClaimAST` Top-level Claim AST envelope. |
| `ClaimAST.is_unresolved` | method | 77 | `def is_unresolved(self) -> bool`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `typing`
- `typing.Any`
- `typing.Literal`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.claims](__init__.md)
- [cognitive_memory.claims.normalize](normalize.md)
- [cognitive_memory.claims.parser](parser.md)
- [cognitive_memory.claims.store](store.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.judgment.relations](../judgment/relations.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/ast.py`](../../../../../service/src/cognitive_memory/claims/ast.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
