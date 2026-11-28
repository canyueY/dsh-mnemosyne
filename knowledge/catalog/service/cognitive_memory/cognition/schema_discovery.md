# cognitive_memory.cognition.schema_discovery

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/schema_discovery.py`](../../../../../service/src/cognitive_memory/cognition/schema_discovery.py) · 187 行 · hash `50a6aabc0b17`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/schema_discovery.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/schema_discovery.py` |
| 模块 | `cognitive_memory.cognition.schema_discovery` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 187 |

## 2. 职责

离线图式发现：从记忆文本聚类生成 CognitiveSchema 候选（不写第二套 LT 事实）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TOKEN_RE` | constant | 14 | `_TOKEN_RE = re.compile('[\\u4e00-\\u9fff]{2}\|[A-Za-z0-9_]{3,}')`  |
| `_STOP` | constant | 15 | `_STOP = frozenset({'主人', '丛雨', '微信', '对话', '片段', '他人', '视野', '拓宽', '眼界', '今天', '昨天', '可以', '没有', '什么', '这个', '那个', '我们', '还是', '因为', '所以', '然后', '已经', '觉得', '知道', '一下',`  |
| `_now` | function | 50 | `def _now() -> str`  |
| `_tokens` | function | 54 | `def _tokens(text: str) -> set[str]`  |
| `_jaccard` | function | 64 | `def _jaccard(a: set[str], b: set[str]) -> float`  |
| `discover_schema_candidates` | function | 72 | `def discover_schema_candidates(service: MemoryService, *, limit_memories: int=200, min_cluster: int=3, min_similarity: float=0.22, persist: bool=True) -> dict[str, Any]` 规则聚类发现图式候选；默认仅 PROPOSED，不自动 ACTIVE。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `collections`
- `collections.defaultdict`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `re`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/schema_discovery.py`](../../../../../service/src/cognitive_memory/cognition/schema_discovery.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
