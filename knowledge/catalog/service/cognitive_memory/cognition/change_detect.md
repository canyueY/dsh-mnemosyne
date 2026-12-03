# cognitive_memory.cognition.change_detect

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/change_detect.py`](../../../../../service/src/cognitive_memory/cognition/change_detect.py) · 226 行 · hash `eedc796975cf`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/change_detect.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/change_detect.py` |
| 模块 | `cognitive_memory.cognition.change_detect` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 226 |

## 2. 职责

P2：变化检测与状态演化候选（默认 dry-run，不直接覆盖事实）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TOKEN_RE` | constant | 14 | `_TOKEN_RE = re.compile('[\\u4e00-\\u9fff]{2}\|[A-Za-z0-9_]{3,}')`  |
| `_tokens` | function | 17 | `def _tokens(text: str) -> set[str]`  |
| `_jaccard` | function | 21 | `def _jaccard(a: set[str], b: set[str]) -> float`  |
| `_loads_meta` | function | 29 | `def _loads_meta(raw: str \| None) -> dict[str, Any]`  |
| `find_related_memories` | function | 37 | `def find_related_memories(conn: sqlite3.Connection, *, content: str, limit: int=8) -> list[sqlite3.Row]`  |
| `classify_change` | function | 60 | `def classify_change(new_content: str, old_content: str, *, new_meta: dict[str, Any] \| None=None, old_meta: dict[str, Any] \| None=None) -> dict[str, Any]` 比较新旧内容，产出变化候选（证据不足 → uncertain）。 |
| `detect_changes_for_observation` | function | 133 | `def detect_changes_for_observation(service: MemoryService, observation_id: str, *, dry_run: bool=True, apply_l2: bool=False) -> dict[str, Any]` 对单条观察做相关记忆变化检测。 dry_run=True：只返回候选。 apply_l2=True 且 confidence≥0.7：写 supersedes 关系；corrects/supersedes 可标旧记忆 superseded。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.spatiotemporal`
- `cognitive_memory.domain.spatiotemporal.get_spatiotemporal`
- `json`
- `re`
- `sqlite3`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.domain.spatiotemporal](../domain/spatiotemporal.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.change_plan](change_plan.md)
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

直接打开 [`service/src/cognitive_memory/cognition/change_detect.py`](../../../../../service/src/cognitive_memory/cognition/change_detect.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
