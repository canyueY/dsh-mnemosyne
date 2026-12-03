# cognitive_memory.strategy.experience_store

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/experience_store.py`](../../../../../service/src/cognitive_memory/strategy/experience_store.py) · 124 行 · hash `c995f4447be3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/experience_store.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/experience_store.py` |
| 模块 | `cognitive_memory.strategy.experience_store` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 124 |

## 2. 职责

First-class Experience rows (task/action/outcome material).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 14 | `def _now() -> str`  |
| `_new_id` | function | 18 | `def _new_id(prefix: str='exp') -> str`  |
| `ExperienceStore` | class | 22 | `class ExperienceStore`  |
| `ExperienceStore.__init__` | method | 23 | `def __init__(self, db: Database) -> None`  |
| `ExperienceStore.create` | method | 27 | `def create(self, *, context: dict[str, Any] \| None=None, action: dict[str, Any] \| None=None, outcome: dict[str, Any] \| None=None, memory_ids: list[str] \| None=None, claim_ids: list[str] \| None=None, reward: float \| None=None, bank_id: str='personal', source: str='manual') -> dict[str, Any]`  |
| `ExperienceStore.get` | method | 82 | `def get(self, experience_id: str) -> dict[str, Any] \| None`  |
| `ExperienceStore.list` | method | 89 | `def list(self, *, bank_id: str \| None=None, limit: int=50) -> list[dict[str, Any]]`  |
| `ExperienceStore._row` | method | 110 | `def _row(row: Any) -> dict[str, Any]`  |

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

直接打开 [`service/src/cognitive_memory/strategy/experience_store.py`](../../../../../service/src/cognitive_memory/strategy/experience_store.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
