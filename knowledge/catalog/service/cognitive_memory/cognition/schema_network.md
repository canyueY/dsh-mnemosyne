# cognitive_memory.cognition.schema_network

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/schema_network.py`](../../../../../service/src/cognitive_memory/cognition/schema_network.py) · 317 行 · hash `dd25202f00df`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/schema_network.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/schema_network.py` |
| 模块 | `cognitive_memory.cognition.schema_network` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 317 |

## 2. 职责

图式网络（E2.4）：拆分 / 合并 / 影响追踪。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_links` | function | 12 | `def _links(sch: dict[str, Any]) -> list[dict[str, Any]]`  |
| `_append_link` | function | 17 | `def _append_link(sch: dict[str, Any], link: dict[str, Any]) -> list[dict[str, Any]]`  |
| `impact_of_schema` | function | 25 | `def impact_of_schema(service: MemoryService, schema_id: str) -> dict[str, Any]` 影响面：证据引用、网络邻居、变更计划。 |
| `split_schema` | function | 79 | `def split_schema(service: MemoryService, schema_id: str, *, child_specs: list[dict[str, Any]], note: str='', confirm: bool=False, existing_plan_id: str \| None=None, _governance_preauthorized: bool=False, preview: bool=False) -> dict[str, Any]` 将一图式拆为多个子图式；默认只出变更计划。 落盘需 confirm + SCHEMA_MUTATION（confirm alone 不足）。 |
| `merge_schemas` | function | 196 | `def merge_schemas(service: MemoryService, schema_ids: list[str], *, name: str \| None=None, note: str='', confirm: bool=False, existing_plan_id: str \| None=None, _governance_preauthorized: bool=False, preview: bool=False) -> dict[str, Any]` 合并多个图式为一；默认计划。落盘需 confirm + SCHEMA_MUTATION。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.governance.schema_governance`
- `cognitive_memory.governance.schema_governance.authorize_schema_mutation`
- `cognitive_memory.governance.schema_governance.schema_transaction`
- `cognitive_memory.tms.schema_bridge`
- `cognitive_memory.tms.schema_bridge.analyze_schema_impact_tms`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.governance.schema_governance](../governance/schema_governance.md)
- [cognitive_memory.tms.schema_bridge](../tms/schema_bridge.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.schema_ops](schema_ops.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/schema_network.py`](../../../../../service/src/cognitive_memory/cognition/schema_network.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
