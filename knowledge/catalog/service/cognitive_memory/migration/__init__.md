# cognitive_memory.migration

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/__init__.py`](../../../../../service/src/cognitive_memory/migration/__init__.py) · 36 行 · hash `2d675445ad48`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/migration/__init__.py` |
| 模块 | `cognitive_memory.migration` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 36 |

## 2. 职责

A-MEM → 认知记忆（Mnemosyne）迁移引擎 + Phase4 Interchange/Staging。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.engine`
- `cognitive_memory.engine.MemoryMigrationEngine`
- `cognitive_memory.engine.MigrationConfig`
- `cognitive_memory.engine.MigrationReport`
- `cognitive_memory.interchange`
- `cognitive_memory.interchange.InterchangeRecord`
- `cognitive_memory.interchange.parse_interchange`
- `cognitive_memory.models`
- `cognitive_memory.models.MappedRecord`
- `cognitive_memory.models.SourceRecord`
- `cognitive_memory.models.WriteResult`
- `cognitive_memory.staging`
- `cognitive_memory.staging.StagingBatch`
- `cognitive_memory.staging.StagingStore`
- `cognitive_memory.staging.approve_batch`
- `cognitive_memory.staging.commit_batch`
- `cognitive_memory.staging.dedupe_records`
- `cognitive_memory.staging.preview_batch`
- `cognitive_memory.staging.reject_batch`
- `cognitive_memory.staging.rollback_batch`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.cli](../cli.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p9_claim_dry_run](../../../tests/unit/test_p9_claim_dry_run.md)
- [unit.test_p9_claim_trial](../../../tests/unit/test_p9_claim_trial.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_staging_dedupe_rollback](../../../tests/unit/test_staging_dedupe_rollback.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/__init__.py`](../../../../../service/src/cognitive_memory/migration/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
