# cognitive_memory.migration.sources

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/sources.py`](../../../../../service/src/cognitive_memory/migration/sources.py) · 91 行 · hash `5590004a9ef3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/sources.md` |
| 源码路径 | `service/src/cognitive_memory/migration/sources.py` |
| 模块 | `cognitive_memory.migration.sources` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 91 |

## 2. 职责

迁移源：JSONL / A-MEM 桥接。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `iter_jsonl` | function | 14 | `def iter_jsonl(path: Path) -> Iterator[SourceRecord]`  |
| `source_record_from_dict` | function | 30 | `def source_record_from_dict(obj: dict, *, fallback_id: str='') -> SourceRecord`  |
| `iter_amem_bridge` | function | 50 | `def iter_amem_bridge(project_root: Path) -> Iterator[SourceRecord]` 经桌宠 `Murasame.a_mem_bridge` 读取运行中/本地 A-MEM。 |
| `load_source` | function | 81 | `def load_source(*, jsonl: str \| Path \| None=None, project_root: str \| Path \| None=None) -> list[SourceRecord]`  |

## 4. 导入与依赖

原始导入：

- `Murasame.a_mem_bridge`
- `Murasame.a_mem_bridge.get_a_mem_engine`
- `Murasame.utils`
- `Murasame.utils.get_config`
- `__future__`
- `__future__.annotations`
- `cognitive_memory.migration.models`
- `cognitive_memory.migration.models.SourceRecord`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`
- `typing`
- `typing.Iterator`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.migration.models](models.md)

## 5. 被谁使用

- [cognitive_memory.cli](../cli.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/sources.py`](../../../../../service/src/cognitive_memory/migration/sources.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
