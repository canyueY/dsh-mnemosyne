# cognitive_memory.cognition.persistence

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/persistence.py`](../../../../../service/src/cognitive_memory/cognition/persistence.py) · 176 行 · hash `0cd8710c20da`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/persistence.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/persistence.py` |
| 模块 | `cognitive_memory.cognition.persistence` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 176 |

## 2. 职责

P5：持续性 / 跨场景模式候选（只产趋势候选，不自动升格为事实）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_CJK_RUN` | constant | 15 | `_CJK_RUN = re.compile('[\\u4e00-\\u9fff]+')`  |
| `_STOP` | constant | 16 | `_STOP = frozenset({'主人', '丛雨', '微信', '对话', '片段', '系统', '今天', '昨天', '明天', '下午', '晚上', '早上', '继续', '真的', '一个', '我们', '什么', '这个', '那个', '可以', '没有', '就是', '还是', '因为', '所以',`  |
| `_day` | function | 56 | `def _day(ts: str \| None) -> str`  |
| `_extract_topics` | function | 61 | `def _extract_topics(content: str, *, limit: int=16) -> list[str]` CJK 重叠二字/三字，避免贪心块把关键词吞掉（如「滑板」→「下午滑板」）。 |
| `scan_persistence_patterns` | function | 83 | `def scan_persistence_patterns(service: MemoryService, *, limit_obs: int=400, min_days: int=3, min_count: int=3) -> dict[str, Any]` 扫描观察：跨日重复主题 → habit/interest 趋势候选；同空间重复 → 场景条件化候选。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.get_spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.parse_ts`
- `collections`
- `collections.defaultdict`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `re`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/persistence.py`](../../../../../service/src/cognitive_memory/cognition/persistence.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
