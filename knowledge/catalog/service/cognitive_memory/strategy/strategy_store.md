# cognitive_memory.strategy.strategy_store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/strategy_store.py`](../../../../../service/src/cognitive_memory/strategy/strategy_store.py) · 236 行 · hash `61fc504e500e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/strategy_store.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/strategy_store.py` |
| 模块 | `cognitive_memory.strategy.strategy_store` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 236 |

## 2. 职责

Strategy + StrategyLog persistence. ACTIVE requires RL_POLICY_DEPLOYMENT.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 20 | `def _now() -> str`  |
| `_new_id` | function | 24 | `def _new_id(prefix: str='str') -> str`  |
| `StrategyStore` | class | 28 | `class StrategyStore`  |
| `StrategyStore.__init__` | method | 29 | `def __init__(self, db: Database) -> None`  |
| `StrategyStore.propose` | method | 33 | `def propose(self, name: str, *, description: str='', scope: dict[str, Any] \| None=None, status: str=StrategyStatus.PROPOSED.value) -> dict[str, Any]`  |
| `StrategyStore.get` | method | 78 | `def get(self, strategy_id: str) -> dict[str, Any] \| None`  |
| `StrategyStore.list` | method | 85 | `def list(self, *, status: str \| None=None, limit: int=50) -> list[dict[str, Any]]`  |
| `StrategyStore.set_status` | method | 100 | `def set_status(self, strategy_id: str, status: str) -> dict[str, Any]`  |
| `StrategyStore.activate` | method | 126 | `def activate(self, strategy_id: str) -> dict[str, Any]`  |
| `StrategyStore.retire` | method | 129 | `def retire(self, strategy_id: str) -> dict[str, Any]`  |
| `StrategyStore.update_propensity` | method | 132 | `def update_propensity(self, strategy_id: str, propensity: dict[str, Any]) -> dict[str, Any]`  |
| `StrategyStore.log` | method | 144 | `def log(self, strategy_id: str, *, experience_id: str \| None=None, decision: str='', outcome: str='', propensity: float \| None=None, overlap: float \| None=None, detail: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `StrategyStore.list_logs` | method | 194 | `def list_logs(self, strategy_id: str, *, limit: int=100) -> list[dict[str, Any]]`  |
| `StrategyStore._row` | method | 223 | `def _row(row: Any) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.CapabilityLockedError`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.capability_gate.require_capability`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.models`
- `cognitive_memory.strategy.models.StrategyStatus`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](../governance/capability_gate.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.strategy.models](models.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.governance.reinforcement_learning](../governance/reinforcement_learning.md)
- [cognitive_memory.strategy](__init__.md)
- [cognitive_memory.strategy.metacontroller](metacontroller.md)
- [cognitive_memory.strategy.offline_eval](offline_eval.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/strategy_store.py`](../../../../../service/src/cognitive_memory/strategy/strategy_store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
