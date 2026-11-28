# cognitive_memory.governance.capability_gate

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/capability_gate.py`](../../../../../service/src/cognitive_memory/governance/capability_gate.py) · 189 行 · hash `32cf8002b039`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/capability_gate.md` |
| 源码路径 | `service/src/cognitive_memory/governance/capability_gate.py` |
| 模块 | `cognitive_memory.governance.capability_gate` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 189 |

## 2. 职责

Capability Gate：条件解锁 · 硬锁执行入口 · 审计。默认全部 LOCKED。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CAPABILITIES` | constant | 13 | `CAPABILITIES = ('SCHEMA_AUTO_EVOLUTION', 'SCHEMA_MUTATION', 'BANDIT_EXPERIMENT', 'RL_OFFLINE_TRAINING', 'RL_POLICY_DEPLOYMENT', 'ADVANCED_VALUE_EVALUATION', 'AUTONOMOUS_VALUE_`  |
| `_LEVELS` | constant | 27 | `_LEVELS = frozenset({'LOCKED', 'EXPERIMENTAL', 'CONTROLLED', 'ACTIVE', 'SUSPENDED'})`  |
| `_now` | function | 30 | `def _now() -> str`  |
| `_new_id` | function | 34 | `def _new_id(prefix: str='cga') -> str`  |
| `ensure_default_capabilities` | function | 38 | `def ensure_default_capabilities(db: Database) -> None`  |
| `list_capabilities` | function | 59 | `def list_capabilities(db: Database) -> list[dict[str, Any]]`  |
| `check_capability` | function | 86 | `def check_capability(db: Database, capability: str) -> dict[str, Any]`  |
| `set_capability_level` | function | 120 | `def set_capability_level(db: Database, capability: str, *, level: str, enabled: bool \| None=None, actor: str='external_governance') -> dict[str, Any]` 仅供外部治理调用；不暴露给 Agent 自改。 |
| `CapabilityLockedError` | class | 177 | `class CapabilityLockedError`  |
| `CapabilityLockedError.__init__` | method | 178 | `def __init__(self, capability: str, detail: str='')`  |
| `require_capability` | function | 184 | `def require_capability(db: Database, capability: str) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [mnemosyne_claim_ga_check](../../../service-scripts/mnemosyne_claim_ga_check.md)
- [verify_theory_loops](../../../service-scripts/verify_theory_loops.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.cognition.schema_ops](../cognition/schema_ops.md)
- [cognitive_memory.governance](__init__.md)
- [cognitive_memory.governance.ab_experiment](ab_experiment.md)
- [cognitive_memory.governance.access](access.md)
- [cognitive_memory.governance.reinforcement_learning](reinforcement_learning.md)
- [cognitive_memory.governance.schema_governance](schema_governance.md)
- [cognitive_memory.governance.value_system](value_system.md)
- [cognitive_memory.strategy.offline_eval](../strategy/offline_eval.md)
- [cognitive_memory.strategy.strategy_store](../strategy/strategy_store.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../tests/unit/test_schema_network.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/capability_gate.py`](../../../../../service/src/cognitive_memory/governance/capability_gate.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
