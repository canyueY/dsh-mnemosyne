# unit.test_judgment_contracts

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_judgment_contracts.py`](../../../../service/tests/unit/test_judgment_contracts.py) · 111 行 · hash `913be8e67f87`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_judgment_contracts.md` |
| 源码路径 | `service/tests/unit/test_judgment_contracts.py` |
| 模块 | `unit.test_judgment_contracts` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 111 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TruthValueTests` | class | 18 | `class TruthValueTests`  |
| `TruthValueTests.test_and_table` | method | 19 | `def test_and_table(self) -> None`  |
| `TruthValueTests.test_or_table` | method | 35 | `def test_or_table(self) -> None`  |
| `TruthValueTests.test_not` | method | 51 | `def test_not(self) -> None`  |
| `RelationResultTests` | class | 57 | `class RelationResultTests`  |
| `RelationResultTests._atom` | method | 58 | `def _atom(self, arg: str, *, scope: dict \| None=None) -> ClaimAST`  |
| `RelationResultTests.test_same_as_reflexive_symmetric_transitive` | method | 64 | `def test_same_as_reflexive_symmetric_transitive(self) -> None`  |
| `RelationResultTests.test_semantic_similar_not_same_as` | method | 79 | `def test_semantic_similar_not_same_as(self) -> None`  |
| `RelationResultTests.test_scope_mismatch` | method | 86 | `def test_scope_mismatch(self) -> None`  |
| `RelationResultTests.test_unresolved_abstain` | method | 93 | `def test_unresolved_abstain(self) -> None`  |
| `RelationResultTests.test_illegal_combo_rejected` | method | 100 | `def test_illegal_combo_rejected(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Unresolved`
- `cognitive_memory.judgment.relations`
- `cognitive_memory.judgment.relations.ClaimRelation`
- `cognitive_memory.judgment.relations.RelationDecision`
- `cognitive_memory.judgment.relations.RelationResult`
- `cognitive_memory.judgment.relations.evaluate_same_as`
- `cognitive_memory.judgment.truth_value`
- `cognitive_memory.judgment.truth_value.TruthValue`
- `cognitive_memory.judgment.truth_value.tv_and`
- `cognitive_memory.judgment.truth_value.tv_not`
- `cognitive_memory.judgment.truth_value.tv_or`
- `pydantic`
- `pydantic.ValidationError`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](../../service/cognitive_memory/claims/ast.md)
- [cognitive_memory.judgment.relations](../../service/cognitive_memory/judgment/relations.md)
- [cognitive_memory.judgment.truth_value](../../service/cognitive_memory/judgment/truth_value.md)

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

直接打开 [`service/tests/unit/test_judgment_contracts.py`](../../../../service/tests/unit/test_judgment_contracts.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
