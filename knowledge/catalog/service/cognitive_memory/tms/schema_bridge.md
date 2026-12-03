# cognitive_memory.tms.schema_bridge

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tms/schema_bridge.py`](../../../../../service/src/cognitive_memory/tms/schema_bridge.py) · 175 行 · hash `d2ab90513107`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tms/schema_bridge.md` |
| 源码路径 | `service/src/cognitive_memory/tms/schema_bridge.py` |
| 模块 | `cognitive_memory.tms.schema_bridge` |
| 分类 | `service/tms` |
| 文档类型 | `service` |
| 行数 | 175 |

## 2. 职责

Bridge cognitive schemas into TMS for impact / reevaluate (no auto overwrite).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_REL_TO_KIND` | constant | 14 | `_REL_TO_KIND = {'supports': 'support', 'SUPPORTS': 'support', 'contradicts': 'contradict', 'CONTRADICTS': 'contradict', 'dependsOn': 'support', 'DEPENDS_ON': 'support', 'refin`  |
| `_schema_node` | function | 34 | `def _schema_node(schema_id: str) -> str`  |
| `build_schema_tms` | function | 38 | `def build_schema_tms(service: MemoryService, schema_id: str, *, engine: TruthMaintenanceEngine \| None=None) -> tuple[TruthMaintenanceEngine, dict[str, Any]]` Load seed schema + 1-hop neighbors into a TMS engine snapshot. |
| `analyze_schema_impact_tms` | function | 117 | `def analyze_schema_impact_tms(service: MemoryService, schema_id: str) -> dict[str, Any]` TMS-backed impact: reevaluate tasks only — never recursive overwrite. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.judgment.truth_value`
- `cognitive_memory.judgment.truth_value.TruthValue`
- `cognitive_memory.tms.engine`
- `cognitive_memory.tms.engine.TruthMaintenanceEngine`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.BeliefStatus`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.judgment.truth_value](../judgment/truth_value.md)
- [cognitive_memory.tms.engine](engine.md)
- [cognitive_memory.tms.models](models.md)

## 5. 被谁使用

- [cognitive_memory.cognition.metacognition](../cognition/metacognition.md)
- [cognitive_memory.cognition.schema_network](../cognition/schema_network.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tms/schema_bridge.py`](../../../../../service/src/cognitive_memory/tms/schema_bridge.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
