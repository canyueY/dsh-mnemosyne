# cognitive_memory.cognition.change_plan

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/change_plan.py`](../../../../../service/src/cognitive_memory/cognition/change_plan.py) · 280 行 · hash `1a9d41b68475`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/change_plan.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/change_plan.py` |
| 模块 | `cognitive_memory.cognition.change_plan` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 280 |

## 2. 职责

ChangePlan：把变化检测候选提升为可审计、默认可 dry-run 的变更计划。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_DETECT_TO_PLAN` | constant | 15 | `_DETECT_TO_PLAN = {'new': 'ADD', 'continues': 'UPDATE', 'evolves': 'UPDATE', 'corrects': 'SUPERSEDE', 'uncertain': 'NO_CHANGE', 'ends': 'UPDATE', 'supersedes': 'SUPERSEDE', 'conf`  |
| `_now` | function | 27 | `def _now() -> str`  |
| `_new_plan_id` | function | 31 | `def _new_plan_id() -> str`  |
| `_risk_and_approval` | function | 35 | `def _risk_and_approval(change_type: str, confidence: float) -> tuple[str, str]`  |
| `candidate_to_plan_payload` | function | 45 | `def candidate_to_plan_payload(observation_id: str, candidate: dict[str, Any]) -> dict[str, Any]`  |
| `build_plans_for_observation` | function | 83 | `def build_plans_for_observation(service: MemoryService, observation_id: str, *, dry_run: bool=True, persist: bool=True) -> dict[str, Any]`  |
| `apply_change_plan` | function | 122 | `def apply_change_plan(service: MemoryService, plan_id: str, *, confirm: bool=False) -> dict[str, Any]` 显式执行计划。高风险或未 confirm 一律拒绝。 |
| `rollback_change_plan` | function | 236 | `def rollback_change_plan(service: MemoryService, plan_id: str) -> dict[str, Any]` 按 rollback_reference 恢复 status / content。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.change_detect`
- `cognitive_memory.cognition.change_detect.detect_changes_for_observation`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.change_detect](change_detect.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/change_plan.py`](../../../../../service/src/cognitive_memory/cognition/change_plan.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
