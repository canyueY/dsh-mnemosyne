# legacy.dsh-plugin.service.src.mnemosyne.main

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/main.py`](../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/main.py) · 127 行 · hash `1a9b912ca579`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/main.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/main.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.main` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 127 |

## 2. 职责

入口：启动 REST（127.0.0.1 随机端口）+ 后台 Dispatcher；可选 MCP stdio。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `main` | function | 14 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `mnemosyne.bootstrap`
- `mnemosyne.bootstrap.build_context`
- `mnemosyne.bootstrap.write_service_json`
- `mnemosyne.mcp.server`
- `mnemosyne.mcp.server.run_mcp_stdio`
- `os`
- `sys`
- `threading`
- `uvicorn`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../../../../tests/cognitive/test_golden_samples.md)
- [contract.test_answer_selection_adapter_e2e](../../../../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../../../../tests/contract/test_answer_selection_api.md)
- [contract.test_clean_bank_lifecycle](../../../../../../tests/contract/test_clean_bank_lifecycle.md)
- [contract.test_dsh_adapter_thin_e2e](../../../../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../../../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../../../../../tests/contract/test_external_agent.md)
- [contract.test_memory_continuity_e2e](../../../../../../tests/contract/test_memory_continuity_e2e.md)
- [contract.test_session_recovery_e2e](../../../../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_staged_content_import](../../../../../../tests/contract/test_staged_content_import.md)
- [contract.test_standalone_consumer_e2e](../../../../../../tests/contract/test_standalone_consumer_e2e.md)
- [contract.test_storage_provider_boundary](../../../../../../tests/contract/test_storage_provider_boundary.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../../../../tests/fixtures/music_domain_pack.v1.md)
- [recovery.test_consumer_watermarks](../../../../../../tests/recovery/test_consumer_watermarks.md)
- [recovery.test_outbox_recovery](../../../../../../tests/recovery/test_outbox_recovery.md)
- [service/tests/retrieval/fixtures/trigger_cases.json](../../../../../../tests/retrieval/fixtures/trigger_cases.md)
- [security.test_policy_enforcement](../../../../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../../../../tests/unit/test_agent_grants.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/main.py`](../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/main.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
