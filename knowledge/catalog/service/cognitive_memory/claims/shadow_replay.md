# cognitive_memory.claims.shadow_replay

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/shadow_replay.py`](../../../../../service/src/cognitive_memory/claims/shadow_replay.py) · 164 行 · hash `39843c1f20f2`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/shadow_replay.md` |
| 源码路径 | `service/src/cognitive_memory/claims/shadow_replay.py` |
| 模块 | `cognitive_memory.claims.shadow_replay` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 164 |

## 2. 职责

P2 read-only shadow replay: Memory → Claim into a separate shadow DB.

Never writes to the source memory.db. Never marks Verified. Never backfills prod Claims.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 20 | `def _now() -> str`  |
| `ShadowReplayReport` | class | 25 | `class ShadowReplayReport`  |
| `ShadowReplayReport.to_dict` | method | 37 | `def to_dict(self) -> dict[str, Any]`  |
| `_open_source_readonly` | function | 41 | `def _open_source_readonly(path: Path) -> sqlite3.Connection`  |
| `sample_memory_rows` | function | 48 | `def sample_memory_rows(source: sqlite3.Connection, *, limit: int=50) -> list[dict[str, Any]]`  |
| `run_shadow_replay` | function | 74 | `def run_shadow_replay(source_db: Path, shadow_db: Path, *, limit: int=50) -> ShadowReplayReport`  |
| `main` | function | 143 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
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
- `sqlite3`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](store.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.retrieval.live_eval](../retrieval/live_eval.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/shadow_replay.py`](../../../../../service/src/cognitive_memory/claims/shadow_replay.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
