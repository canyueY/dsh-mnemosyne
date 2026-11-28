# cognitive_memory.storage.migrations

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/storage/migrations.py`](../../../../../service/src/cognitive_memory/storage/migrations.py) · 913 行 · hash `d0baa5a4818d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/storage/migrations.md` |
| 源码路径 | `service/src/cognitive_memory/storage/migrations.py` |
| 模块 | `cognitive_memory.storage.migrations` |
| 分类 | `service/storage` |
| 文档类型 | `service` |
| 行数 | 913 |

## 2. 职责

SQLite schema migrations（V1.0 核心表）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `apply_migrations` | function | 881 | `def apply_migrations(conn: sqlite3.Connection) -> list[str]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `sqlite3`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [mnemosyne_claim_ga_check](../../../service-scripts/mnemosyne_claim_ga_check.md)
- [cognitive_memory.storage.db](db.md)
- [cognitive_memory.tracing.health_probes](../tracing/health_probes.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 6. 契约事实

### 数据库表

- `ab_exposures`
- `ab_outcomes`
- `agent_audit`
- `agent_grants`
- `authority_state`
- `capability_audit`
- `capability_permissions`
- `change_candidates`
- `change_plans`
- `claim_decision_records`
- `claim_evidence`
- `claim_lifecycle_events`
- `claims`
- `cognitive_change_plans`
- `cognitive_learning_updates`
- `cognitive_result_cache`
- `cognitive_schemas`
- `cognitive_task_feedback`
- `cognitive_task_runs`
- `cognitive_validation_suites`
- `consumer_effects`
- `consumer_event_dedupe`
- `consumer_watermarks`
- `derivation_manifests`
- `emotion_candidates`
- `events`
- `evidences`
- `execution_actions`
- `experiences`
- `fault_cases`
- `fault_stages`
- `idempotency_keys`
- `identity_principals`
- `inbox`
- `judgment_traces`
- `knowledge_nodes`
- `memories`
- `memory_banks`
- `memory_evidence`
- `memory_feedback`
- `memory_relations`
- `memory_versions`
- `observations`
- `outbox`
- `schema_migrations`
- `schema_proposal_commits`
- `schema_versions`
- `session_checkpoints`
- `session_deliveries`
- `session_messages`
- `source_revision_tombstones`
- `strategies`
- `strategy_learning_candidates`
- `strategy_logs`
- `tasks`
- `tms_beliefs`
- `tms_justifications`
- `usage_ledger_entries`
- `value_soft_prefs`
- `verification_records`
- `worker_artifacts`
- `worker_leases`


## 7. 关联测试

- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/storage/migrations.py`](../../../../../service/src/cognitive_memory/storage/migrations.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
