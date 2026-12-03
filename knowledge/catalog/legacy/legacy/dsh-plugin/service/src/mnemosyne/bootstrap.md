# legacy.dsh-plugin.service.src.mnemosyne.bootstrap

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/bootstrap.py`](../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/bootstrap.py) · 92 行 · hash `cd14298bb5e8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/bootstrap.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/bootstrap.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.bootstrap` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 92 |

## 2. 职责

装配 Database / EventBus / MemoryService / Dispatcher / FastAPI。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AppContext` | class | 22 | `class AppContext`  |
| `_resolve_token` | function | 34 | `def _resolve_token() -> str`  |
| `build_context` | function | 43 | `def build_context(*, data_dir: str \| None=None, host: str='127.0.0.1', port: int=0, token: str \| None=None) -> AppContext`  |
| `write_service_json` | function | 72 | `def write_service_json(ctx: AppContext, bound_port: int) -> Path`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `dataclasses`
- `dataclasses.dataclass`
- `json`
- `mnemosyne.api.app`
- `mnemosyne.api.app.create_app`
- `mnemosyne.core.service`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.events.bus`
- `mnemosyne.events.bus.EventBus`
- `mnemosyne.jobs.dispatcher`
- `mnemosyne.jobs.dispatcher.BackgroundRuntime`
- `mnemosyne.storage.db`
- `mnemosyne.storage.db.Database`
- `mnemosyne.storage.paths`
- `mnemosyne.storage.paths.ensure_layout`
- `os`
- `pathlib`
- `pathlib.Path`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../../../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../../../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../../../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../../../../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../../../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../../../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../../../../tests/contract/test_standalone_consumer_e2e.md)
- [recovery.test_consumer_watermarks](../../../../../../tests/recovery/test_consumer_watermarks.md)
- [security.test_policy_enforcement](../../../../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../../../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../../../../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../../../../../tests/unit/test_agent_grants.md)
- [unit.test_answer_selection](../../../../../../tests/unit/test_answer_selection.md)
- [unit.test_attributed_feedback_learning](../../../../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_audit_regressions](../../../../../../tests/unit/test_audit_regressions.md)
- [unit.test_bootstrap_lifecycle](../../../../../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_claim_temporal](../../../../../../tests/unit/test_claim_temporal.md)
- [unit.test_cognitive_health_probes](../../../../../../tests/unit/test_cognitive_health_probes.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/bootstrap.py`](../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/bootstrap.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
