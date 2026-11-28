# cognitive_memory.cognition.metacognition

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/metacognition.py`](../../../../../service/src/cognitive_memory/cognition/metacognition.py) · 88 行 · hash `96d671de6c80`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/metacognition.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/metacognition.py` |
| 模块 | `cognitive_memory.cognition.metacognition` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 88 |

## 2. 职责

元认知反思 stub：结构化输出；不把 LLM 自说自话当验证证据。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 12 | `def _now() -> str`  |
| `reflect` | function | 16 | `def reflect(service: MemoryService, *, judgment: str='', schema_ids: list[str] \| None=None, memory_ids: list[str] \| None=None) -> dict[str, Any]` 检查依赖图式证据是否充分、是否有反例、是否过度泛化。 |
| `analyze_impact` | function | 80 | `def analyze_impact(service: MemoryService, schema_id: str) -> dict[str, Any]` P4：TMS 影响预览 + 重评任务；禁止无条件递归覆盖。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.strategy.metacontroller`
- `cognitive_memory.strategy.metacontroller.schedule`
- `cognitive_memory.tms.schema_bridge`
- `cognitive_memory.tms.schema_bridge.analyze_schema_impact_tms`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.strategy.metacontroller](../strategy/metacontroller.md)
- [cognitive_memory.tms.schema_bridge](../tms/schema_bridge.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/metacognition.py`](../../../../../service/src/cognitive_memory/cognition/metacognition.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
