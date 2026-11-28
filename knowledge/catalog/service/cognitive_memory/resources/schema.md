# service/src/cognitive_memory/resources/schema.json

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/resources/schema.json`](../../../../../service/src/cognitive_memory/resources/schema.json) · 104 行 · hash `da933d2c1215`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/resources/schema.md` |
| 源码路径 | `service/src/cognitive_memory/resources/schema.json` |
| 模块 | `-` |
| 分类 | `service/resources` |
| 文档类型 | `service` |
| 行数 | 104 |

## 2. 职责

schema.json configuration

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

_无显式导入。_

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `additionalProperties`
- `properties`
- `required`
- `title`
- `type`


## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/resources/schema.json`](../../../../../service/src/cognitive_memory/resources/schema.json)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
