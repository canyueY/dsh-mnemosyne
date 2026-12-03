# cognitive_memory.strategy.propensity

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/propensity.py`](../../../../../service/src/cognitive_memory/strategy/propensity.py) · 106 行 · hash `159479e45312`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/propensity.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/propensity.py` |
| 模块 | `cognitive_memory.strategy.propensity` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 106 |

## 2. 职责

Propensity / overlap — statistics only, no online RL updates.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_token_set` | function | 9 | `def _token_set(payload: dict[str, Any] \| None) -> set[str]`  |
| `compute_overlap` | function | 24 | `def compute_overlap(a: dict[str, Any] \| None, b: dict[str, Any] \| None) -> dict[str, Any]` Jaccard overlap on context/action token sets. |
| `compute_propensity` | function | 45 | `def compute_propensity(experiences: list[dict[str, Any]], *, strategy_scope: dict[str, Any] \| None=None) -> dict[str, Any]` Offline propensity snapshot from Experience rewards + scope overlap. Never mutates Strategy status. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.governance.reinforcement_learning](../governance/reinforcement_learning.md)
- [cognitive_memory.strategy](__init__.md)
- [cognitive_memory.strategy.metacontroller](metacontroller.md)
- [cognitive_memory.strategy.offline_eval](offline_eval.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_off_policy_evaluation](../../../tests/unit/test_off_policy_evaluation.md)
- [unit.test_p5_strategy](../../../tests/unit/test_p5_strategy.md)
- [unit.test_p6_propensity_schedule](../../../tests/unit/test_p6_propensity_schedule.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/propensity.py`](../../../../../service/src/cognitive_memory/strategy/propensity.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
