# cognitive_memory.storage.db

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/storage/db.py`](../../../../../service/src/cognitive_memory/storage/db.py) · 92 行 · hash `8ab02f54afd4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/storage/db.md` |
| 源码路径 | `service/src/cognitive_memory/storage/db.py` |
| 模块 | `cognitive_memory.storage.db` |
| 分类 | `service/storage` |
| 文档类型 | `service` |
| 行数 | 92 |

## 2. 职责

SQLite 连接与事务辅助（单连接 + 锁，便于 Windows 下干净关闭）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `Database` | class | 16 | `class Database`  |
| `Database.__init__` | method | 17 | `def __init__(self, path: Path)`  |
| `Database.connect` | method | 24 | `def connect(self) -> sqlite3.Connection`  |
| `Database.ensure_schema` | method | 34 | `def ensure_schema(self) -> list[str]`  |
| `Database.close` | method | 58 | `def close(self) -> None`  |
| `Database.exclusive` | method | 67 | `def exclusive(self) -> Iterator[sqlite3.Connection]` 持锁访问共享连接（dispatcher 等跨语句读写必须走这里）。 |
| `Database.transaction` | method | 73 | `def transaction(self) -> Iterator[sqlite3.Connection]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.migrations`
- `cognitive_memory.storage.migrations.MIGRATIONS`
- `cognitive_memory.storage.migrations.apply_migrations`
- `contextlib`
- `contextlib.contextmanager`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `threading`
- `typing`
- `typing.Iterator`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.migrations](migrations.md)

## 5. 被谁使用

- [mnemosyne_claim_ga_check](../../../service-scripts/mnemosyne_claim_ga_check.md)
- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.claims.shadow_replay](../claims/shadow_replay.md)
- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.attributed_feedback](../cognition/attributed_feedback.md)
- [cognitive_memory.cognition.execution_receipts](../cognition/execution_receipts.md)
- [cognitive_memory.cognition.session_checkpoint](../cognition/session_checkpoint.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.evidence.derivation](../evidence/derivation.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.fault.inject](../fault/inject.md)
- [cognitive_memory.fault.pipeline](../fault/pipeline.md)
- [cognitive_memory.fault.repair](../fault/repair.md)
- [cognitive_memory.fault.rollback](../fault/rollback.md)
- [cognitive_memory.fault.store](../fault/store.md)
- [cognitive_memory.fault.validation](../fault/validation.md)
- [cognitive_memory.governance.ab_experiment](../governance/ab_experiment.md)
- [cognitive_memory.governance.capability_gate](../governance/capability_gate.md)
- [cognitive_memory.governance.reinforcement_learning](../governance/reinforcement_learning.md)
- [cognitive_memory.governance.value_system](../governance/value_system.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive_memory.migration.claim_trial](../migration/claim_trial.md)
- [cognitive_memory.migration.text_book_import](../migration/text_book_import.md)
- [cognitive_memory.onboarding](../onboarding.md)
- [cognitive_memory.retrieval.live_eval](../retrieval/live_eval.md)
- [cognitive_memory.storage.provider](provider.md)
- [cognitive_memory.strategy.experience_store](../strategy/experience_store.md)
- [cognitive_memory.strategy.fencing](../strategy/fencing.md)
- [cognitive_memory.strategy.metacontroller](../strategy/metacontroller.md)
- [cognitive_memory.strategy.offline_eval](../strategy/offline_eval.md)
- [cognitive_memory.strategy.strategy_store](../strategy/strategy_store.md)
- [cognitive_memory.strategy.watermarks](../strategy/watermarks.md)
- [cognitive_memory.tms.store](../tms/store.md)
- [cognitive_memory.tms.tombstone](../tms/tombstone.md)
- [cognitive_memory.tracing.cost_ledger](../tracing/cost_ledger.md)
- [cognitive_memory.tracing.health_probes](../tracing/health_probes.md)
- [cognitive_memory.verification.persist](../verification/persist.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_meta_task_queue](../../../tests/unit/test_meta_task_queue.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_storage_provider_boundary](../../../tests/contract/test_storage_provider_boundary.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_meta_task_queue](../../../tests/unit/test_meta_task_queue.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/storage/db.py`](../../../../../service/src/cognitive_memory/storage/db.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
