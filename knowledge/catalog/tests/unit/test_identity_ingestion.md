# unit.test_identity_ingestion

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_identity_ingestion.py`](../../../../service/tests/unit/test_identity_ingestion.py) · 102 行 · hash `e1e08242649f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_identity_ingestion.md` |
| 源码路径 | `service/tests/unit/test_identity_ingestion.py` |
| 模块 | `unit.test_identity_ingestion` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 102 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `IdentityIngestionTests` | class | 22 | `class IdentityIngestionTests`  |
| `IdentityIngestionTests.setUp` | method | 23 | `def setUp(self) -> None`  |
| `IdentityIngestionTests.tearDown` | method | 30 | `def tearDown(self) -> None`  |
| `IdentityIngestionTests.test_default_principals_seeded` | method | 34 | `def test_default_principals_seeded(self) -> None`  |
| `IdentityIngestionTests.test_ingest_attaches_identity` | method | 45 | `def test_ingest_attaches_identity(self) -> None`  |
| `IdentityIngestionTests.test_long_term_active_without_sources_coerced` | method | 59 | `def test_long_term_active_without_sources_coerced(self) -> None`  |
| `IdentityIngestionTests.test_long_term_active_with_observation_ok` | method | 80 | `def test_long_term_active_with_observation_ok(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.identity`
- `cognitive_memory.identity.ensure_default_principals`
- `cognitive_memory.identity.list_principals`
- `cognitive_memory.ingestion`
- `cognitive_memory.ingestion.coerce_long_term_status`
- `cognitive_memory.ingestion.ingest_observation`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.ingestion](../../service/cognitive_memory/ingestion/__init__.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)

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

直接打开 [`service/tests/unit/test_identity_ingestion.py`](../../../../service/tests/unit/test_identity_ingestion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
