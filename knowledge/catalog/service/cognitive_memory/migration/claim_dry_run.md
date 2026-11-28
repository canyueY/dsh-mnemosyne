# cognitive_memory.migration.claim_dry_run

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/claim_dry_run.py`](../../../../../service/src/cognitive_memory/migration/claim_dry_run.py) · 232 行 · hash `6d3b30a8dbc3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/claim_dry_run.md` |
| 源码路径 | `service/src/cognitive_memory/migration/claim_dry_run.py` |
| 模块 | `cognitive_memory.migration.claim_dry_run` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 232 |

## 2. 职责

P9 Claim migration dry-run — provenance-gated, read-only by default.

Hard gate: when provenance_complete_rate == 0 (P0.5 finding), production writes
are blocked. Dry-run still emits a plan that routes incomplete provenance to
Unresolved / needs_review and never proposes Verified.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 20 | `def _now() -> str`  |
| `MIN_PROVENANCE_COMPLETE_RATE` | constant | 25 | `MIN_PROVENANCE_COMPLETE_RATE = 0.01`  |
| `DryRunPlan` | class | 29 | `class DryRunPlan`  |
| `DryRunPlan.to_dict` | method | 40 | `def to_dict(self) -> dict[str, Any]`  |
| `_classify_action` | function | 56 | `def _classify_action(*, parse_status: str, provenance_status: str, multi_claim: bool, false_merge_risk: bool) -> dict[str, Any]`  |
| `plan_claim_migration_dry_run` | function | 104 | `def plan_claim_migration_dry_run(samples: Iterable[dict[str, Any]], *, min_provenance_complete_rate: float=MIN_PROVENANCE_COMPLETE_RATE, hash_groups: dict[str, list[str]] \| None=None) -> DryRunPlan` Build a read-only migration plan. Never writes Claim rows. |
| `assert_write_allowed` | function | 217 | `def assert_write_allowed(plan: DryRunPlan) -> dict[str, Any]` Guard for any future write executor — always respects dry-run gate. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.migration_spike.runner`
- `cognitive_memory.migration_spike.runner.assess_provenance`
- `cognitive_memory.migration_spike.runner.assess_security`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`
- `typing.Iterable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.normalize](../claims/normalize.md)
- [cognitive_memory.claims.parser](../claims/parser.md)
- [cognitive_memory.migration_spike.runner](../migration_spike/runner.md)

## 5. 被谁使用

- [cognitive_memory.migration.claim_trial](claim_trial.md)
- [unit.test_p9_claim_dry_run](../../../tests/unit/test_p9_claim_dry_run.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p9_claim_dry_run](../../../tests/unit/test_p9_claim_dry_run.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/claim_dry_run.py`](../../../../../service/src/cognitive_memory/migration/claim_dry_run.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
