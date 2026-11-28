# cognitive_memory.claims.parser

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/parser.py`](../../../../../service/src/cognitive_memory/claims/parser.py) · 335 行 · hash `4b9fb191bb91`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/parser.md` |
| 源码路径 | `service/src/cognitive_memory/claims/parser.py` |
| 模块 | `cognitive_memory.claims.parser` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 335 |

## 2. 职责

Minimal rule-based Claim parser (P0.5).

Conservative: prefers Unresolved over forced Atom.
No LLM calls. Model-assisted path is reserved for later phases.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `PARSER_VERSION` | constant | 26 | `PARSER_VERSION = 'claim.parser.v2'`  |
| `_PREFERENCE` | constant | 28 | `_PREFERENCE = re.compile('^(?P<sub>我\|用户\|主人\|[\\u4e00-\\u9fffA-Za-z0-9_]{1,24}?)\\s*(?P<neg>不\|没)?\\s*(?P<pred>喜欢\|喜爱\|讨厌\|爱听\|偏好)\\s*(?P<obj>.+)', re.UNICODE)`  |
| `_MUSIC_PREF` | constant | 32 | `_MUSIC_PREF = re.compile('偏好(?:艺术家\|歌手\|曲目\|歌曲)?[「『《]?(?P<obj>[^」』》\\n]{1,64})[」』》]?', re.UNICODE)`  |
| `_MUSIC_SAVED` | constant | 36 | `_MUSIC_SAVED = re.compile('收藏了(?:歌曲\|歌单)?[「『《]?(?P<obj>[^」』》(\\n]{1,64})[」』》]?', re.UNICODE)`  |
| `_IS_A` | constant | 40 | `_IS_A = re.compile('^(?P<sub>[^\\s，。！？]{1,24}?)\\s*(?P<rel>不是\|并非\|是\|为)\\s*(?P<obj>[^\\s，。！？]{1,48})$', re.UNICODE)`  |
| `_LOCATED` | constant | 44 | `_LOCATED = re.compile('^(?P<sub>[^\\s，。！？]{1,24}?)\\s*(?P<rel>不位于\|不在\|位于\|在)\\s*(?P<obj>[^\\s，。！？]{1,48})$', re.UNICODE)`  |
| `_COND` | constant | 48 | `_COND = re.compile('(如果\|若\|当)(?P<cond>.{1,40}?)(就\|则\|那么)(?P<cons>.{1,60})', re.UNICODE)`  |
| `_NEG_PREFIX` | constant | 52 | `_NEG_PREFIX = re.compile('^(不是\|并非\|没有\|未)(?P<body>.+)$', re.UNICODE)`  |
| `_DATE` | constant | 53 | `_DATE = re.compile('(20\\d{2}-\\d{2}-\\d{2}\|今天\|昨天\|明天\|今晚\|今早\|上周\|本周\|今年\|去年)')`  |
| `_MULTI_SEP` | constant | 54 | `_MULTI_SEP = re.compile('[;\\n；]\|。(?=.)')`  |
| `ParseResult` | class | 58 | `class ParseResult`  |
| `ParseResult.to_dict` | method | 67 | `def to_dict(self) -> dict[str, Any]`  |
| `_clean` | function | 83 | `def _clean(text: str) -> str`  |
| `_unresolved` | function | 87 | `def _unresolved(text: str, *, missing: list[str], attempts: list[str], reasons: list[str]) -> ClaimAST`  |
| `_try_preference` | function | 100 | `def _try_preference(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_try_music_saved` | function | 141 | `def _try_music_saved(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_try_is_a` | function | 158 | `def _try_is_a(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_try_located` | function | 172 | `def _try_located(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_try_conditional` | function | 186 | `def _try_conditional(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_try_negation_wrap` | function | 199 | `def _try_negation_wrap(text: str, attempts: list[str]) -> ClaimAST \| None`  |
| `_wrap_temporal` | function | 211 | `def _wrap_temporal(text: str, ast: ClaimAST, attempts: list[str]) -> ClaimAST`  |
| `_parse_single` | function | 237 | `def _parse_single(text: str, attempts: list[str], *, allow_negation: bool=True) -> ClaimAST`  |
| `parse_memory_text` | function | 269 | `def parse_memory_text(text: str, *, metadata: dict[str, Any] \| None=None, split_multi: bool=True) -> ParseResult` Parse memory content into ClaimAST candidate(s). |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.AST_VERSION`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Conditional`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Temporal`
- `cognitive_memory.claims.ast.TemporalInterval`
- `cognitive_memory.claims.ast.Unresolved`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalized_hash`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `re`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](ast.md)
- [cognitive_memory.claims.normalize](normalize.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.claims](__init__.md)
- [cognitive_memory.claims.store](store.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.migration.claim_dry_run](../migration/claim_dry_run.md)
- [cognitive_memory.migration.claim_trial](../migration/claim_trial.md)
- [cognitive_memory.migration_spike.runner](../migration_spike/runner.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/parser.py`](../../../../../service/src/cognitive_memory/claims/parser.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
