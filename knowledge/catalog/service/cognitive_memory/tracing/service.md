# cognitive_memory.tracing.service

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tracing/service.py`](../../../../../service/src/cognitive_memory/tracing/service.py) · 88 行 · hash `66e3a922d694`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tracing/service.md` |
| 源码路径 | `service/src/cognitive_memory/tracing/service.py` |
| 模块 | `cognitive_memory.tracing.service` |
| 分类 | `service/tracing` |
| 文档类型 | `service` |
| 行数 | 88 |

## 2. 职责

JudgmentTrace service — governance events are never sampled away.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 14 | `def _now() -> str`  |
| `JudgmentTraceService` | class | 18 | `class JudgmentTraceService`  |
| `JudgmentTraceService.__init__` | method | 19 | `def __init__(self, db=None) -> None`  |
| `JudgmentTraceService.record` | method | 26 | `def record(self, judgment_type: str, *, input_refs: list[str] \| None=None, output_refs: list[str] \| None=None, evidence_refs: list[str] \| None=None, reason_codes: list[str] \| None=None, algorithm_version: str='', rule_version: str='', governance_critical: bool=False, uncertainty: str='unknown', duration_ms: float \| None=None, fail_write: bool=False) -> JudgmentTrace \| None`  |
| `JudgmentTraceService.list_traces` | method | 73 | `def list_traces(self, *, governance_only: bool=False) -> list[JudgmentTrace]`  |
| `JudgmentTraceService.failures` | method | 86 | `def failures(self) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.tracing.models`
- `cognitive_memory.tracing.models.JudgmentTrace`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.tracing.models](models.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.fault.repair](../fault/repair.md)
- [cognitive_memory.governance.schema_governance](../governance/schema_governance.md)
- [cognitive_memory.strategy.task_queue](../strategy/task_queue.md)
- [cognitive_memory.tracing](__init__.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_memory_continuity_e2e](../../../tests/contract/test_memory_continuity_e2e.md)
- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tracing/service.py`](../../../../../service/src/cognitive_memory/tracing/service.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
