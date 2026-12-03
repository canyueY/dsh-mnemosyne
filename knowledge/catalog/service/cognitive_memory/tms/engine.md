# cognitive_memory.tms.engine

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tms/engine.py`](../../../../../service/src/cognitive_memory/tms/engine.py) · 281 行 · hash `cd75acc4264b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tms/engine.md` |
| 源码路径 | `service/src/cognitive_memory/tms/engine.py` |
| 模块 | `cognitive_memory.tms.engine` |
| 分类 | `service/tms` |
| 文档类型 | `service` |
| 行数 | 281 |

## 2. 职责

Truth Maintenance Engine — AND/OR justifications + budgeted propagation.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TruthMaintenanceEngine` | class | 21 | `class TruthMaintenanceEngine`  |
| `TruthMaintenanceEngine.__init__` | method | 22 | `def __init__(self, *, max_nodes: int=64, max_depth: int=16) -> None`  |
| `TruthMaintenanceEngine.set_premise_truth` | method | 31 | `def set_premise_truth(self, node_id: str, value: TruthValue \| str) -> None`  |
| `TruthMaintenanceEngine.add_justification` | method | 44 | `def add_justification(self, conclusion_id: str, premises: list[str], *, kind: str='support', reason: str='', actor: str='', metadata: dict[str, Any] \| None=None) -> Justification`  |
| `TruthMaintenanceEngine.retract_justification` | method | 73 | `def retract_justification(self, justification_id: str) -> bool`  |
| `TruthMaintenanceEngine.belief` | method | 80 | `def belief(self, node_id: str) -> Belief`  |
| `TruthMaintenanceEngine.dependents` | method | 95 | `def dependents(self, node_id: str) -> list[str]`  |
| `TruthMaintenanceEngine._node_in` | method | 103 | `def _node_in(self, node_id: str) -> bool`  |
| `TruthMaintenanceEngine._premise_holds` | method | 106 | `def _premise_holds(self, premise_id: str) -> TruthValue`  |
| `TruthMaintenanceEngine._justification_holds` | method | 116 | `def _justification_holds(self, just: Justification) -> bool`  |
| `TruthMaintenanceEngine._recompute_node` | method | 126 | `def _recompute_node(self, node_id: str) -> BeliefStatus`  |
| `TruthMaintenanceEngine._dependency_edges` | method | 161 | `def _dependency_edges(self) -> dict[str, set[str]]` premise → conclusion edges for SCC. |
| `TruthMaintenanceEngine.mark_scc_unknown` | method | 171 | `def mark_scc_unknown(self) -> list[str]`  |
| `TruthMaintenanceEngine.propagate` | method | 198 | `def propagate(self, seed_ids: list[str], *, max_nodes: int \| None=None, max_depth: int \| None=None, max_elapsed_ms: float=1000) -> PropagateResult`  |
| `TruthMaintenanceEngine.impact` | method | 261 | `def impact(self, node_id: str, *, max_nodes: int=32) -> dict[str, Any]` Downstream impact preview without mutating beyond a dry walk. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.judgment.truth_value`
- `cognitive_memory.judgment.truth_value.TruthValue`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.Belief`
- `cognitive_memory.tms.models.BeliefStatus`
- `cognitive_memory.tms.models.Justification`
- `cognitive_memory.tms.models.PropagateResult`
- `cognitive_memory.tms.scc`
- `cognitive_memory.tms.scc.strongly_connected_components`
- `collections`
- `collections.defaultdict`
- `collections.deque`
- `secrets`
- `time`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.judgment.truth_value](../judgment/truth_value.md)
- [cognitive_memory.tms.models](models.md)
- [cognitive_memory.tms.scc](scc.md)

## 5. 被谁使用

- [cognitive_memory.tms](__init__.md)
- [cognitive_memory.tms.schema_bridge](schema_bridge.md)
- [cognitive_memory.tms.store](store.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tms/engine.py`](../../../../../service/src/cognitive_memory/tms/engine.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
