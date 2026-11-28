# cognitive_memory.retrieval.scoring

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/scoring.py`](../../../../../service/src/cognitive_memory/retrieval/scoring.py) · 85 行 · hash `bea95213bfd7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/scoring.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/scoring.py` |
| 模块 | `cognitive_memory.retrieval.scoring` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 85 |

## 2. 职责

可解释排序：Score = wr*R + wt*T + ws*S + we*E。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TOKEN_RE` | constant | 12 | `_TOKEN_RE = re.compile('[\\u4e00-\\u9fff]{2}\|[A-Za-z0-9_]{3,}')`  |
| `DEFAULT_WEIGHTS` | constant | 14 | `DEFAULT_WEIGHTS = {'r': 0.45, 't': 0.2, 's': 0.2, 'e': 0.15}`  |
| `_tokens` | function | 17 | `def _tokens(text: str) -> set[str]`  |
| `relevance_score` | function | 21 | `def relevance_score(content: str, query: str) -> float`  |
| `status_score` | function | 33 | `def status_score(status: MemoryStatus \| str) -> float`  |
| `evidence_score` | function | 43 | `def evidence_score(memory: Memory) -> float`  |
| `score_memory` | function | 61 | `def score_memory(memory: Memory, query: str, *, mode: str='current', weights: dict[str, float] \| None=None) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.Memory`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.spatiotemporal_score`
- `re`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)

## 5. 被谁使用

- [cognitive_memory.retrieval.pipeline](pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/scoring.py`](../../../../../service/src/cognitive_memory/retrieval/scoring.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
