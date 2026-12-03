# cognitive_memory.bootstrap

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/bootstrap.py`](../../../../service/src/cognitive_memory/bootstrap.py) · 126 行 · hash `a84049de5f3d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/bootstrap.md` |
| 源码路径 | `service/src/cognitive_memory/bootstrap.py` |
| 模块 | `cognitive_memory.bootstrap` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 126 |

## 2. 职责

装配 Database / EventBus / MemoryService / Dispatcher / FastAPI。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AppContext` | class | 22 | `class AppContext`  |
| `_resolve_token` | function | 34 | `def _resolve_token() -> str`  |
| `build_context` | function | 43 | `def build_context(*, data_dir: str \| None=None, host: str='127.0.0.1', port: int=0, token: str \| None=None) -> AppContext`  |
| `write_service_json` | function | 106 | `def write_service_json(ctx: AppContext, bound_port: int) -> Path`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.api.app`
- `cognitive_memory.api.app.create_app`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.ensure_authority_row`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.ensure_default_capabilities`
- `cognitive_memory.identity`
- `cognitive_memory.identity.ensure_default_principals`
- `cognitive_memory.jobs.dispatcher`
- `cognitive_memory.jobs.dispatcher.BackgroundRuntime`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.ensure_default_banks`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.ensure_layout`
- `dataclasses`
- `dataclasses.dataclass`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.api.app](api/app.md)
- [cognitive_memory.core.service](core/service.md)
- [cognitive_memory.events.bus](events/bus.md)
- [cognitive_memory.governance.authority](governance/authority.md)
- [cognitive_memory.governance.capability_gate](governance/capability_gate.md)
- [cognitive_memory.identity](identity/__init__.md)
- [cognitive_memory.jobs.dispatcher](jobs/dispatcher.md)
- [cognitive_memory.memory.banks](memory/banks.md)
- [cognitive_memory.storage.db](storage/db.md)
- [cognitive_memory.storage.paths](storage/paths.md)

## 5. 被谁使用

- [mnemosyne_backup_restore_drill](../../service-scripts/mnemosyne_backup_restore_drill.md)
- [mnemosyne_clean_install_e62](../../service-scripts/mnemosyne_clean_install_e62.md)
- [mnemosyne_production_backup_signoff](../../service-scripts/mnemosyne_production_backup_signoff.md)
- [mnemosyne_readiness_suite](../../service-scripts/mnemosyne_readiness_suite.md)
- [verify_memory_continuity](../../service-scripts/verify_memory_continuity.md)
- [verify_theory_loops](../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.cli](cli.md)
- [cognitive_memory.main](main.md)
- [cognitive_memory.migration.manager](migration/manager.md)
- [cognitive_memory.node_cli](node_cli.md)
- [cognitive_memory.onboarding](onboarding.md)
- [cognitive_memory.tracing.health_probes](tracing/health_probes.md)
- [contract.test_answer_selection_adapter_e2e](../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_consumer_watermarks](../../tests/recovery/test_consumer_watermarks.md)
- [security.test_policy_enforcement](../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../tests/unit/test_agent_grants.md)
- [unit.test_answer_selection](../../tests/unit/test_answer_selection.md)
- [unit.test_attributed_feedback_learning](../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_audit_regressions](../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_claim_temporal](../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_health_probes](../../tests/unit/test_cognitive_health_probes.md)
- [unit.test_context_envelope_budget](../../tests/unit/test_context_envelope_budget.md)
- [unit.test_cutover](../../tests/unit/test_cutover.md)
- [unit.test_derived_freshness](../../tests/unit/test_derived_freshness.md)
- [unit.test_execution_receipts](../../tests/unit/test_execution_receipts.md)
- [unit.test_feedback_promote_loop](../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_mcp_observe_preview](../../tests/unit/test_mcp_observe_preview.md)
- [unit.test_mem0_inspired_bank_search](../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_migration_engine](../../tests/unit/test_migration_engine.md)
- [unit.test_p8_cross_bank_claims](../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_phase4_migration](../../tests/unit/test_phase4_migration.md)
- [unit.test_retrieval_quality_ma](../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_runtime_cost_ledger](../../tests/unit/test_runtime_cost_ledger.md)
- [unit.test_session_checkpoint](../../tests/unit/test_session_checkpoint.md)
- [unit.test_shallow_memory](../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../tests/unit/test_source_coverage_contract.md)
- [unit.test_staging_dedupe_rollback](../../tests/unit/test_staging_dedupe_rollback.md)
- [unit.test_state_history_and_governance](../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../tests/unit/test_theory_loops.md)
- [unit.test_worker_fencing](../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_consumer_watermarks](../../tests/recovery/test_consumer_watermarks.md)
- [security.test_policy_enforcement](../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../tests/unit/test_agent_grants.md)
- [unit.test_answer_selection](../../tests/unit/test_answer_selection.md)
- [unit.test_attributed_feedback_learning](../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_audit_regressions](../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_claim_temporal](../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_health_probes](../../tests/unit/test_cognitive_health_probes.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/bootstrap.py`](../../../../service/src/cognitive_memory/bootstrap.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
