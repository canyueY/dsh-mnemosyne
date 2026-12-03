# cognitive_memory.events.bus

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/events/bus.py`](../../../../../service/src/cognitive_memory/events/bus.py) · 38 行 · hash `88b597003ed3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/events/bus.md` |
| 源码路径 | `service/src/cognitive_memory/events/bus.py` |
| 模块 | `cognitive_memory.events.bus` |
| 分类 | `service/events` |
| 文档类型 | `service` |
| 行数 | 38 |

## 2. 职责

进程内事件总线（订阅者）+ Outbox 持久化由 MemoryService 负责。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `EventBus` | class | 13 | `class EventBus`  |
| `EventBus.__init__` | method | 14 | `def __init__(self) -> None`  |
| `EventBus.subscribe` | method | 18 | `def subscribe(self, event_type: str, handler: Handler) -> None`  |
| `EventBus.publish_local` | method | 23 | `def publish_local(self, envelope: dict[str, Any]) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `collections`
- `collections.defaultdict`
- `threading`
- `typing`
- `typing.Any`
- `typing.Callable`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.events](__init__.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [recovery.test_outbox_recovery](../../../tests/recovery/test_outbox_recovery.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/events/bus.py`](../../../../../service/src/cognitive_memory/events/bus.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
