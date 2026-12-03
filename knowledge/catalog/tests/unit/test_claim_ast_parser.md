# unit.test_claim_ast_parser

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_claim_ast_parser.py`](../../../../service/tests/unit/test_claim_ast_parser.py) · 73 行 · hash `92a522155153`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_claim_ast_parser.md` |
| 源码路径 | `service/tests/unit/test_claim_ast_parser.py` |
| 模块 | `unit.test_claim_ast_parser` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 73 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ClaimAstParserTests` | class | 11 | `class ClaimAstParserTests`  |
| `ClaimAstParserTests.test_preference_atom` | method | 12 | `def test_preference_atom(self) -> None`  |
| `ClaimAstParserTests.test_music_inference_preference` | method | 20 | `def test_music_inference_preference(self) -> None`  |
| `ClaimAstParserTests.test_music_saved_behavior` | method | 30 | `def test_music_saved_behavior(self) -> None`  |
| `ClaimAstParserTests.test_negation_preference` | method | 39 | `def test_negation_preference(self) -> None`  |
| `ClaimAstParserTests.test_conditional` | method | 45 | `def test_conditional(self) -> None`  |
| `ClaimAstParserTests.test_unresolved_long_noise` | method | 49 | `def test_unresolved_long_noise(self) -> None`  |
| `ClaimAstParserTests.test_normalize_deterministic` | method | 54 | `def test_normalize_deterministic(self) -> None`  |
| `ClaimAstParserTests.test_different_args_not_same_hash` | method | 60 | `def test_different_args_not_same_hash(self) -> None`  |
| `ClaimAstParserTests.test_unresolved_serializable` | method | 65 | `def test_unresolved_serializable(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.AST_VERSION`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Unresolved`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalize_ast`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](../../service/cognitive_memory/claims/ast.md)
- [cognitive_memory.claims.normalize](../../service/cognitive_memory/claims/normalize.md)
- [cognitive_memory.claims.parser](../../service/cognitive_memory/claims/parser.md)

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

直接打开 [`service/tests/unit/test_claim_ast_parser.py`](../../../../service/tests/unit/test_claim_ast_parser.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
