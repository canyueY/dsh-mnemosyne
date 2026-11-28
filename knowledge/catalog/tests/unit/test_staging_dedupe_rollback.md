# unit.test_staging_dedupe_rollback

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_staging_dedupe_rollback.py`](../../../../service/tests/unit/test_staging_dedupe_rollback.py) · 158 行 · hash `0afec4ccaecd`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_staging_dedupe_rollback.md` |
| 源码路径 | `service/tests/unit/test_staging_dedupe_rollback.py` |
| 模块 | `unit.test_staging_dedupe_rollback` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 158 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `StagingDedupeRollbackTests` | class | 19 | `class StagingDedupeRollbackTests`  |
| `StagingDedupeRollbackTests.test_dedupe_source_and_content` | method | 20 | `def test_dedupe_source_and_content(self) -> None`  |
| `StagingDedupeRollbackTests.test_preview_applies_dedupe` | method | 51 | `def test_preview_applies_dedupe(self) -> None`  |
| `StagingDedupeRollbackTests.test_soft_and_hard_rollback_layers` | method | 86 | `def test_soft_and_hard_rollback_layers(self) -> None`  |
| `_text` | function | 149 | `def _text(rec: dict) -> str`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.NotFoundError`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.approve_batch`
- `cognitive_memory.migration.staging.commit_batch`
- `cognitive_memory.migration.staging.dedupe_records`
- `cognitive_memory.migration.staging.preview_batch`
- `cognitive_memory.migration.staging.rollback_batch`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.migration.staging](../../service/cognitive_memory/migration/staging.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_staging_dedupe_rollback.py`](../../../../service/tests/unit/test_staging_dedupe_rollback.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
