# cognitive_memory.events.contract

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/events/contract.py`](../../../../../service/src/cognitive_memory/events/contract.py) · 31 行 · hash `d3f0ddfd271e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/events/contract.md` |
| 源码路径 | `service/src/cognitive_memory/events/contract.py` |
| 模块 | `cognitive_memory.events.contract` |
| 分类 | `service/events` |
| 文档类型 | `service` |
| 行数 | 31 |

## 2. 职责

对外合同对外契约（E3.4）：版本化事件类型。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `EVENT_CONTRACT_VERSION` | constant | 8 | `EVENT_CONTRACT_VERSION = 1`  |
| `event_contract_snapshot` | function | 22 | `def event_contract_snapshot() -> dict[str, Any]`  |
| `validate_event_type` | function | 29 | `def validate_event_type(event_type: str) -> bool`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.events](__init__.md)
- [cognitive_memory.memory.contract](../memory/contract.md)
- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/events/contract.py`](../../../../../service/src/cognitive_memory/events/contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
