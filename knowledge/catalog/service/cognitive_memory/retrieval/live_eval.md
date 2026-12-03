# cognitive_memory.retrieval.live_eval

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/live_eval.py`](../../../../../service/src/cognitive_memory/retrieval/live_eval.py) · 259 行 · hash `3acc5e3b41e5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/live_eval.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/live_eval.py` |
| 模块 | `cognitive_memory.retrieval.live_eval` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 259 |

## 2. 职责

P3 live RO eval: semantic assist + Evidence materialize (shadow only).

Never writes to source memory.db. Never Verified. Never prod Claim/Evidence backfill.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TOKEN_RE` | constant | 22 | `_TOKEN_RE = re.compile('[\\u4e00-\\u9fff]{2}\|[A-Za-z0-9_]{3,}')`  |
| `_now` | function | 25 | `def _now() -> str`  |
| `_tokens` | function | 29 | `def _tokens(text: str) -> set[str]`  |
| `_fts_like_ids` | function | 33 | `def _fts_like_ids(query: str, corpus: list[dict[str, Any]], *, limit: int=8) -> list[str]`  |
| `LiveEvalReport` | class | 53 | `class LiveEvalReport`  |
| `LiveEvalReport.to_dict` | method | 71 | `def to_dict(self) -> dict[str, Any]`  |
| `_sample_evidence_links` | function | 75 | `def _sample_evidence_links(conn: sqlite3.Connection, *, limit: int=50) -> list[dict[str, Any]]`  |
| `run_live_eval` | function | 98 | `def run_live_eval(source_db: Path, shadow_db: Path, *, memory_limit: int=80, query_limit: int=20, evidence_limit: int=40) -> LiveEvalReport`  |
| `main` | function | 236 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.claims.shadow_replay`
- `cognitive_memory.claims.shadow_replay._open_source_readonly`
- `cognitive_memory.claims.shadow_replay.sample_memory_rows`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.retrieval.semantic_sidepath`
- `cognitive_memory.retrieval.semantic_sidepath.evaluate_assist`
- `cognitive_memory.retrieval.semantic_sidepath.pool_suggest`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `dataclasses`
- `dataclasses.asdict`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `pathlib`
- `pathlib.Path`
- `re`
- `sqlite3`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.shadow_replay](../claims/shadow_replay.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)
- [cognitive_memory.retrieval.semantic_sidepath](semantic_sidepath.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/live_eval.py`](../../../../../service/src/cognitive_memory/retrieval/live_eval.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
