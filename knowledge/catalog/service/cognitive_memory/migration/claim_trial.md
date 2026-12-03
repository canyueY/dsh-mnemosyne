# cognitive_memory.migration.claim_trial

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/claim_trial.py`](../../../../../service/src/cognitive_memory/migration/claim_trial.py) · 246 行 · hash `481a2ead074f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/claim_trial.md` |
| 源码路径 | `service/src/cognitive_memory/migration/claim_trial.py` |
| 模块 | `cognitive_memory.migration.claim_trial` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 246 |

## 2. 职责

P9 small-scale trial migration — scratch DB only; never touches production.

Pipeline:
  dry-run plan → (optional) write proposed Claims into scratch DB
  → consistency check → rollback scratch writes

Provenance gate still applies: write_blocked plans refuse scratch writes.
Synthetic `provenance_status=complete` fixtures may pass the gate for drills.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 28 | `def _now() -> str`  |
| `assess_provenance_strict` | function | 32 | `def assess_provenance_strict(sample: dict[str, Any]) -> dict[str, Any]` Stricter complete predicate for trial fixtures (never invent sources). |
| `run_scratch_trial` | function | 54 | `def run_scratch_trial(samples: list[dict[str, Any]], *, scratch_db_path: str \| Path, apply_writes: bool=False, rollback: bool=True) -> dict[str, Any]` Execute a bounded trial against an ephemeral SQLite file. |
| `build_synthetic_complete_samples` | function | 229 | `def build_synthetic_complete_samples(n: int=3) -> list[dict[str, Any]]` Fixtures that satisfy strict complete provenance for scratch trials. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.migration.claim_dry_run`
- `cognitive_memory.migration.claim_dry_run.DryRunPlan`
- `cognitive_memory.migration.claim_dry_run._classify_action`
- `cognitive_memory.migration.claim_dry_run.assert_write_allowed`
- `cognitive_memory.migration_spike.runner`
- `cognitive_memory.migration_spike.runner.assess_provenance`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.parser](../claims/parser.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.migration.claim_dry_run](claim_dry_run.md)
- [cognitive_memory.migration_spike.runner](../migration_spike/runner.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [unit.test_p9_claim_trial](../../../tests/unit/test_p9_claim_trial.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p9_claim_trial](../../../tests/unit/test_p9_claim_trial.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/claim_trial.py`](../../../../../service/src/cognitive_memory/migration/claim_trial.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
