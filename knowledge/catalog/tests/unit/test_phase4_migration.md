# unit.test_phase4_migration

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_phase4_migration.py`](../../../../service/tests/unit/test_phase4_migration.py) · 131 行 · hash `ca88df4c0e12`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_phase4_migration.md` |
| 源码路径 | `service/tests/unit/test_phase4_migration.py` |
| 模块 | `unit.test_phase4_migration` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 131 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `Phase4MigrationTests` | class | 26 | `class Phase4MigrationTests`  |
| `Phase4MigrationTests.test_interchange_preserves_unknown_fields` | method | 27 | `def test_interchange_preserves_unknown_fields(self) -> None`  |
| `Phase4MigrationTests.test_staging_requires_approval` | method | 42 | `def test_staging_requires_approval(self) -> None`  |
| `Phase4MigrationTests.test_three_importers_and_mem0_and_export` | method | 73 | `def test_three_importers_and_mem0_and_export(self) -> None`  |
| `Phase4MigrationTests.test_compat_gateway_dual_off_by_default` | method | 116 | `def test_compat_gateway_dual_off_by_default(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.AuthorityState`
- `cognitive_memory.governance.authority.get_authority`
- `cognitive_memory.migration.compat_gateway`
- `cognitive_memory.migration.compat_gateway.CompatGateway`
- `cognitive_memory.migration.compat_gateway.CompatMode`
- `cognitive_memory.migration.export_interchange`
- `cognitive_memory.migration.export_interchange.export_interchange_jsonl`
- `cognitive_memory.migration.importers`
- `cognitive_memory.migration.importers.iter_markdown`
- `cognitive_memory.migration.importers.iter_sqlite_table`
- `cognitive_memory.migration.interchange`
- `cognitive_memory.migration.interchange.parse_interchange`
- `cognitive_memory.migration.mem0_adapter`
- `cognitive_memory.migration.mem0_adapter.iter_mem0_payloads`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.StagingStore`
- `cognitive_memory.migration.staging.approve_batch`
- `cognitive_memory.migration.staging.commit_batch`
- `cognitive_memory.migration.staging.preview_batch`
- `cognitive_memory.migration.staging.reject_batch`
- `json`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.governance.authority](../../service/cognitive_memory/governance/authority.md)
- [cognitive_memory.migration.compat_gateway](../../service/cognitive_memory/migration/compat_gateway.md)
- [cognitive_memory.migration.export_interchange](../../service/cognitive_memory/migration/export_interchange.md)
- [cognitive_memory.migration.importers](../../service/cognitive_memory/migration/importers.md)
- [cognitive_memory.migration.interchange](../../service/cognitive_memory/migration/interchange.md)
- [cognitive_memory.migration.mem0_adapter](../../service/cognitive_memory/migration/mem0_adapter.md)
- [cognitive_memory.migration.staging](../../service/cognitive_memory/migration/staging.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 数据库表

- `memories`


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_phase4_migration.py`](../../../../service/tests/unit/test_phase4_migration.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
