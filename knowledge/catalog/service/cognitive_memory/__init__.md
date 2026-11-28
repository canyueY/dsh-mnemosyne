# cognitive_memory

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/__init__.py`](../../../../service/src/cognitive_memory/__init__.py) · 4 行 · hash `b15879919015`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/__init__.py` |
| 模块 | `cognitive_memory` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 4 |

## 2. 职责

DSH 外置认知记忆服务。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

_无显式导入。_

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.node_cli](node_cli.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../tests/contract/test_answer_selection_api.md)
- [contract.test_clean_bank_lifecycle](../../tests/contract/test_clean_bank_lifecycle.md)
- [contract.test_dsh_adapter_thin_e2e](../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../tests/contract/test_external_agent.md)
- [contract.test_openapi_contract](../../tests/contract/test_openapi_contract.md)
- [contract.test_session_recovery_e2e](../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../tests/contract/test_standalone_consumer_e2e.md)
- [contract.test_storage_provider_boundary](../../tests/contract/test_storage_provider_boundary.md)
- [recovery.test_consumer_watermarks](../../tests/recovery/test_consumer_watermarks.md)
- [recovery.test_outbox_recovery](../../tests/recovery/test_outbox_recovery.md)
- [security.test_policy_enforcement](../../tests/security/test_policy_enforcement.md)
- [support](../../tests/support.md)
- [unit.test_access_enforcement](../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../tests/unit/test_agent_grants.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/__init__.py`](../../../../service/src/cognitive_memory/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
