# cognitive_memory.cognition.reevaluate

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/reevaluate.py`](../../../../../service/src/cognitive_memory/cognition/reevaluate.py) · 122 行 · hash `ec828c86a9c4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/reevaluate.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/reevaluate.py` |
| 模块 | `cognitive_memory.cognition.reevaluate` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 122 |

## 2. 职责

P4：重新评估调度逻辑（运行态任务，不另建个人记忆库）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 14 | `def _now() -> datetime`  |
| `list_reevaluation_targets` | function | 18 | `def list_reevaluation_targets(service: MemoryService, *, limit: int=40) -> list[dict[str, Any]]` 找出需要重新评估的记忆：过期、reevaluationAt 到期、历史空间仍标 active。 |
| `run_reevaluation` | function | 73 | `def run_reevaluation(service: MemoryService, *, dry_run: bool=True, limit: int=40, apply_l2: bool=False) -> dict[str, Any]` 执行一轮重新评估。 L1（默认）：只列出目标。 L2（apply_l2）：对 expired 且 status=active 的记忆，把 temporal.status 标 uncertain（不删内容）。 L3：冲突/重要纠正仍只返回候选，由 Agent 决定是否问用户。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.attach_spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.get_spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.is_temporally_expired`
- `cognitive_memory.domain.spatiotemporal.parse_ts`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/reevaluate.py`](../../../../../service/src/cognitive_memory/cognition/reevaluate.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
