# cognitive_memory.governance.ab_experiment

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/ab_experiment.py`](../../../../../service/src/cognitive_memory/governance/ab_experiment.py) · 247 行 · hash `e845bec9d948`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/ab_experiment.md` |
| 源码路径 | `service/src/cognitive_memory/governance/ab_experiment.py` |
| 模块 | `cognitive_memory.governance.ab_experiment` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 247 |

## 2. 职责

Online A/B metrics — exposures/outcomes only.

Requires BANDIT_EXPERIMENT for assign/record/report.
Never deploys Strategy ACTIVE. Never marks Claim Verified.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SEMANTIC_ASSIST_EXPERIMENT` | constant | 23 | `SEMANTIC_ASSIST_EXPERIMENT = 'semantic_assist.v1'`  |
| `STRATEGY_EXPERIMENT` | constant | 24 | `STRATEGY_EXPERIMENT = 'strategy.propensity.v1'`  |
| `_now` | function | 27 | `def _now() -> str`  |
| `_new_id` | function | 31 | `def _new_id(prefix: str='abx') -> str`  |
| `_require_bandit` | function | 35 | `def _require_bandit(db: Database) -> dict[str, Any]`  |
| `assign_arm` | function | 48 | `def assign_arm(db: Database, experiment_id: str, *, subject_key: str='', context: dict[str, Any] \| None=None, arms: tuple[str, ...]=('control', 'treatment')) -> dict[str, Any]` Deterministic 50/50 arm assignment + exposure log. |
| `record_outcome` | function | 96 | `def record_outcome(db: Database, exposure_id: str, *, reward: float \| None=None, label: str='', detail: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `report` | function | 143 | `def report(db: Database, experiment_id: str, *, limit: int=500) -> dict[str, Any]`  |
| `resolve_semantic_assist_arm` | function | 211 | `def resolve_semantic_assist_arm(db: Database, *, enabled: bool, subject_key: str='', query: str='') -> dict[str, Any]` If enabled+unlocked: assign arm and return whether assist should run. control → assist False; treatment → assist True. If disabled or locked: passthrough (calle… |

### `resolve_semantic_assist_arm`

If enabled+unlocked: assign arm and return whether assist should run.
control → assist False; treatment → assist True.
If disabled or locked: passthrough (caller keeps its semantic_assist flag).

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
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.retrieval.pipeline](../retrieval/pipeline.md)
- [cognitive_memory.strategy.metacontroller](../strategy/metacontroller.md)
- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p5_ab_metacontroller](../../../tests/unit/test_p5_ab_metacontroller.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/ab_experiment.py`](../../../../../service/src/cognitive_memory/governance/ab_experiment.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
