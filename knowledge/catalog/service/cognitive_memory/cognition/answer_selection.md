# cognitive_memory.cognition.answer_selection

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/answer_selection.py`](../../../../../service/src/cognitive_memory/cognition/answer_selection.py) · 752 行 · hash `38291918a3db`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/answer_selection.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/answer_selection.py` |
| 模块 | `cognitive_memory.cognition.answer_selection` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 752 |

## 2. 职责

AnswerSelection：有限结构化目标下的当前/历史答案选择（E03）。

读路径：不写入 Claim verified。复用 parser、ClaimStore、Derivation 修订重查。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_utcnow` | function | 22 | `def _utcnow() -> datetime`  |
| `_parse_ts` | function | 26 | `def _parse_ts(value: str \| None) -> datetime \| None`  |
| `_in_interval` | function | 41 | `def _in_interval(at: datetime, start: str \| None, end: str \| None) -> bool` 有效区间 [from, to)。 |
| `_unwrap_atom` | function | 52 | `def _unwrap_atom(node: Any) -> tuple[Atom \| None, bool, dict[str, Any]]` 返回 (atom, negated, scope_hints)。 |
| `AnswerSelectionService` | class | 84 | `class AnswerSelectionService`  |
| `AnswerSelectionService.__init__` | method | 85 | `def __init__(self, service: Any, *, clock: Clock \| None=None) -> None`  |
| `AnswerSelectionService.select_answer` | method | 92 | `def select_answer(self, *, bank_id: str='personal', query: str='', target: dict[str, Any] \| None=None, context: dict[str, Any] \| None=None, at: str \| None=None, mode: str='current', budget: dict[str, Any] \| None=None, expected_source_revisions: list[dict[str, Any]] \| None=None, current_source_revisions: dict[str, str] \| None=None, principal: Any \| None=None) -> dict[str, Any]`  |
| `AnswerSelectionService._resolve_target` | method | 375 | `def _resolve_target(self, *, query: str, target: dict[str, Any] \| None) -> tuple[dict[str, Any] \| None, dict[str, Any]]`  |
| `AnswerSelectionService._list_bank_claims` | method | 410 | `def _list_bank_claims(self, *, bank_id: str, limit: int=200) -> list[dict[str, Any]]`  |
| `AnswerSelectionService._match_claim` | method | 428 | `def _match_claim(self, claim: dict[str, Any], *, subject: str, predicate: str, at: datetime, mode: str, context: dict[str, Any], want_negation: bool \| None, target_arguments: list[Any] \| None=None) -> dict[str, Any] \| None`  |
| `AnswerSelectionService._source_readiness` | method | 566 | `def _source_readiness(self, claim: dict[str, Any]) -> dict[str, Any]` Return structured provenance readiness for one Claim. - support: a valid support Evidence or a live source Memory - counter: explicitly registered counter Evide… |
| `AnswerSelectionService._enforce_call_budget` | method | 663 | `def _enforce_call_budget(self, *, correlation_id: str, attempt: int, budget: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any] \| None`  |
| `AnswerSelectionService._result` | method | 716 | `def _result(self, decision_id: str, trace_id: str, *, status: str, reason_codes: list[str], selected: list[dict[str, Any]] \| None=None, alternatives: list[dict[str, Any]] \| None=None, evidence_refs: list[str] \| None=None, counterevidence_refs: list[str] \| None=None, source_revisions: list[dict[str, Any]] \| None=None, budget_usage: dict[str, Any] \| None=None, checks_complete: bool=False, applicability: dict[str, Any] \| None=None, extras: dict[str, Any] \| None=None) -> dict[str, Any]`  |

### `AnswerSelectionService._source_readiness`

Return structured provenance readiness for one Claim.

- support: a valid support Evidence or a live source Memory
- counter: explicitly registered counter Evidence (never eligible alone)
- unknown: an Evidence object with unknown/empty provenance (not support)

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Unresolved`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.tracing.cost_ledger`
- `cognitive_memory.tracing.cost_ledger.UsageLedger`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`
- `typing.Callable`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](../claims/ast.md)
- [cognitive_memory.claims.parser](../claims/parser.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.evidence.derivation](../evidence/derivation.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.tracing.cost_ledger](../tracing/cost_ledger.md)

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [cognitive_memory.api.app](../api/app.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/answer_selection.py`](../../../../../service/src/cognitive_memory/cognition/answer_selection.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
