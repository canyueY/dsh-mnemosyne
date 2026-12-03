# cognitive_memory.sdk

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/sdk/__init__.py`](../../../../../service/src/cognitive_memory/sdk/__init__.py) · 7 行 · hash `ebed4acc1c27`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/sdk/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/sdk/__init__.py` |
| 模块 | `cognitive_memory.sdk` |
| 分类 | `service/sdk` |
| 文档类型 | `service` |
| 行数 | 7 |

## 2. 职责

薄 Python SDK（E3.3）：非 DSH 第二 Consumer。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.sdk.client`
- `cognitive_memory.sdk.client.MnemosyneClient`
- `cognitive_memory.sdk.client.MnemosyneClientError`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.sdk.client](client.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.adapters.dsh_http](../adapters/dsh_http.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_execution_outcome_e2e](../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/sdk/__init__.py`](../../../../../service/src/cognitive_memory/sdk/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
