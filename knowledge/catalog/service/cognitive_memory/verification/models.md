# cognitive_memory.verification.models

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/verification/models.py`](../../../../../service/src/cognitive_memory/verification/models.py) · 54 行 · hash `739bf93c2eaf`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/verification/models.md` |
| 源码路径 | `service/src/cognitive_memory/verification/models.py` |
| 模块 | `cognitive_memory.verification.models` |
| 分类 | `service/verification` |
| 文档类型 | `service` |
| 行数 | 54 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `VerificationStatus` | class | 10 | `class VerificationStatus`  |
| `VerificationResult` | class | 19 | `class VerificationResult`  |
| `VerificationRecord` | class | 31 | `class VerificationRecord` Only VerificationEngine may create records that authorize Verified status. |
| `VerificationRecord._verified_needs_evidence` | method | 48 | `def _verified_needs_evidence(self) -> 'VerificationRecord'`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `enum`
- `enum.Enum`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `pydantic.model_validator`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.verification](__init__.md)
- [cognitive_memory.verification.engine](engine.md)
- [cognitive_memory.verification.persist](persist.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_feedback_promote_loop](../../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/verification/models.py`](../../../../../service/src/cognitive_memory/verification/models.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
