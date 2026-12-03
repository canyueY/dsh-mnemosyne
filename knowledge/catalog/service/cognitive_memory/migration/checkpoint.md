# cognitive_memory.migration.checkpoint

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration/checkpoint.py`](../../../../../service/src/cognitive_memory/migration/checkpoint.py) · 72 行 · hash `99a728402b9e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration/checkpoint.md` |
| 源码路径 | `service/src/cognitive_memory/migration/checkpoint.py` |
| 模块 | `cognitive_memory.migration.checkpoint` |
| 分类 | `service/migration` |
| 文档类型 | `service` |
| 行数 | 72 |

## 2. 职责

迁移断点：按 source_id 记录已处理项，支持续跑。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 13 | `def _now() -> str`  |
| `CheckpointStore` | class | 18 | `class CheckpointStore`  |
| `CheckpointStore.load` | method | 26 | `def load(cls, path: Path) -> CheckpointStore`  |
| `CheckpointStore.is_done` | method | 38 | `def is_done(self, source_id: str) -> bool`  |
| `CheckpointStore.mark_done` | method | 41 | `def mark_done(self, source_id: str, *, observation_id: str \| None=None, memory_id: str \| None=None, skipped: bool=False) -> None`  |
| `CheckpointStore.mark_failed` | method | 57 | `def mark_failed(self, source_id: str, error: str) -> None`  |
| `CheckpointStore.save` | method | 60 | `def save(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.migration.engine](engine.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration/checkpoint.py`](../../../../../service/src/cognitive_memory/migration/checkpoint.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
