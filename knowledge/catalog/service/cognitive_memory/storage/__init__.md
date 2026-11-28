# cognitive_memory.storage

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/storage/__init__.py`](../../../../../service/src/cognitive_memory/storage/__init__.py) · 26 行 · hash `0f9e6d6704be`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/storage/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/storage/__init__.py` |
| 模块 | `cognitive_memory.storage` |
| 分类 | `service/storage` |
| 文档类型 | `service` |
| 行数 | 26 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.db`
- `cognitive_memory.db.Database`
- `cognitive_memory.paths`
- `cognitive_memory.paths.MEMORY_BANK_NAME`
- `cognitive_memory.paths.copy_memory_bank`
- `cognitive_memory.paths.default_data_root`
- `cognitive_memory.paths.ensure_layout`
- `cognitive_memory.paths.legacy_dsh_data_root`
- `cognitive_memory.paths.memory_bank_display_name`
- `cognitive_memory.paths.migration_status`
- `cognitive_memory.provider`
- `cognitive_memory.provider.SqliteStorageProvider`
- `cognitive_memory.provider.StorageProvider`
- `cognitive_memory.provider.assert_component_uses_provider`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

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
- [unit.test_memory_bank_paths](../../../tests/unit/test_memory_bank_paths.md)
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

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/storage/__init__.py`](../../../../../service/src/cognitive_memory/storage/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
