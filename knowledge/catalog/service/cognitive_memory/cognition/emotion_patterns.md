# cognitive_memory.cognition.emotion_patterns

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/emotion_patterns.py`](../../../../../service/src/cognitive_memory/cognition/emotion_patterns.py) · 143 行 · hash `63c2ebea9e91`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/emotion_patterns.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/emotion_patterns.py` |
| 模块 | `cognitive_memory.cognition.emotion_patterns` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 143 |

## 2. 职责

P4：个体情绪—行为模式扫描（趋势候选；默认不升格 LT）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_day` | function | 15 | `def _day(ts: str \| None) -> str`  |
| `scan_emotion_behavior_patterns` | function | 20 | `def scan_emotion_behavior_patterns(service: MemoryService, *, limit_obs: int=400, min_days: int=2, min_count: int=2) -> dict[str, Any]` 从观察 mnemosyne / emotion_candidates 汇总 (emotion, behavior) 跨日共现。 |
| `lookup_pattern_match` | function | 113 | `def lookup_pattern_match(service: MemoryService, *, emotion: str, behaviors: list[str], limit_obs: int=200) -> dict[str, Any]` 给评估用：若历史中有同情绪+行为跨日共现，返回 match∈[0,1]。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.emotion`
- `cognitive_memory.domain.emotion.get_mnemosyne`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.parse_ts`
- `collections`
- `collections.defaultdict`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.emotion](../domain/emotion.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.emotion_extract](emotion_extract.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/emotion_patterns.py`](../../../../../service/src/cognitive_memory/cognition/emotion_patterns.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
