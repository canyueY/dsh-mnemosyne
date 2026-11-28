# cognitive_memory.migration_spike.sampler

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration_spike/sampler.py`](../../../../../service/src/cognitive_memory/migration_spike/sampler.py) · 225 行 · hash `f5ebea984e3f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration_spike/sampler.md` |
| 源码路径 | `service/src/cognitive_memory/migration_spike/sampler.py` |
| 模块 | `cognitive_memory.migration_spike.sampler` |
| 分类 | `service/migration_spike` |
| 文档类型 | `service` |
| 行数 | 225 |

## 2. 职责

Stratified read-only Memory sampler for P0.5 (never writes).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `STRATA` | constant | 12 | `STRATA = ('S1_simple_fact', 'S2_preference', 'S3_temporal', 'S4_conditional', 'S5_negation', 'S6_synonym_candidate', 'S7_conflict_candidate', 'S8_incomplete_provenance',`  |
| `_connect_ro` | function | 26 | `def _connect_ro(db_path: Path) -> sqlite3.Connection`  |
| `_parse_meta` | function | 33 | `def _parse_meta(raw: str \| None) -> dict[str, Any]`  |
| `_row_to_sample` | function | 40 | `def _row_to_sample(row: sqlite3.Row, *, stratum: str, case_id: str) -> dict[str, Any]`  |
| `_fetch` | function | 59 | `def _fetch(conn: sqlite3.Connection, where: str, *, params: tuple[Any, ...]=(), limit: int=10, order: str='m.created_at DESC') -> list[sqlite3.Row]`  |
| `sample_memories` | function | 85 | `def sample_memories(db_path: str \| Path, *, per_stratum: int=10, total_target: int=100) -> list[dict[str, Any]]` Return ~100 stratified samples. Read-only. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `json`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.migration_spike](__init__.md)
- [cognitive_memory.migration_spike.runner](runner.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration_spike/sampler.py`](../../../../../service/src/cognitive_memory/migration_spike/sampler.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
