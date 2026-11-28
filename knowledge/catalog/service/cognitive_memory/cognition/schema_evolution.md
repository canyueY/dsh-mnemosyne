# cognitive_memory.cognition.schema_evolution

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/schema_evolution.py`](../../../../../service/src/cognitive_memory/cognition/schema_evolution.py) · 143 行 · hash `b6598cdce205`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/schema_evolution.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/schema_evolution.py` |
| 模块 | `cognitive_memory.cognition.schema_evolution` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 143 |

## 2. 职责

图式演化：同化 / 顺应 / 冲突 / 平衡。

对应笔记中的 Piaget 图式理论，但不引入新的数据库表：
- 复用 `cognitive_schemas` + `schema_versions` + `network_links`；
- 只在 schema payload 内记录 `evolution_history`；
- 不静默覆盖冲突：冲突必须进入 CONTESTED，由后续计划/人工处理。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ASSIMILATION` | constant | 16 | `ASSIMILATION = 'assimilation'`  |
| `ACCOMMODATION` | constant | 17 | `ACCOMMODATION = 'accommodation'`  |
| `CONFLICT` | constant | 18 | `CONFLICT = 'conflict'`  |
| `classify_evolution` | function | 21 | `def classify_evolution(*, supporting_count: int, counter_count: int, applicability_changed: bool=False) -> str` 按证据结构判断新经验与旧图式的关系。 - 没有反证：同化； - 有反证但仍是少数：顺应（修正图式，不丢弃）； - 反证达到/超过支持证据：冲突（进入 CONTESTED）。 |
| `evolve_schema` | function | 44 | `def evolve_schema(service: MemoryService, schema_id: str, *, supporting: list[str] \| None=None, counter: list[str] \| None=None, applicability: dict[str, Any] \| None=None, confidence_delta: float=0.0, reason: str='', confirm: bool=False) -> dict[str, Any]` 把一条新经验并入图式；默认 dry-run，confirm 后写版本。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.governance.schema_governance`
- `cognitive_memory.governance.schema_governance.authorize_schema_mutation`
- `cognitive_memory.governance.schema_governance.schema_transaction`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.governance.schema_governance](../governance/schema_governance.md)

## 5. 被谁使用

- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/schema_evolution.py`](../../../../../service/src/cognitive_memory/cognition/schema_evolution.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
