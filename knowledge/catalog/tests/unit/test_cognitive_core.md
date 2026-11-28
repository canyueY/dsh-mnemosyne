# unit.test_cognitive_core

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_cognitive_core.py`](../../../../service/tests/unit/test_cognitive_core.py) · 124 行 · hash `95c35ddb4bee`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_cognitive_core.md` |
| 源码路径 | `service/tests/unit/test_cognitive_core.py` |
| 模块 | `unit.test_cognitive_core` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 124 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CognitiveCoreTests` | class | 28 | `class CognitiveCoreTests`  |
| `CognitiveCoreTests.setUp` | method | 29 | `def setUp(self) -> None`  |
| `CognitiveCoreTests.tearDown` | method | 38 | `def tearDown(self) -> None`  |
| `CognitiveCoreTests.test_evidence_attach_has_provenance` | method | 42 | `def test_evidence_attach_has_provenance(self) -> None`  |
| `CognitiveCoreTests.test_bank_isolation_shared_not_in_personal_search` | method | 78 | `def test_bank_isolation_shared_not_in_personal_search(self) -> None`  |
| `CognitiveCoreTests.test_authority_state_machine` | method | 106 | `def test_authority_state_machine(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.ConflictError`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.evidence`
- `cognitive_memory.evidence.EvidenceAttachIn`
- `cognitive_memory.evidence.EvidenceKind`
- `cognitive_memory.evidence.ValidationState`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.AuthorityState`
- `cognitive_memory.governance.authority.ensure_authority_row`
- `cognitive_memory.identity`
- `cognitive_memory.identity.ensure_default_principals`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.ensure_default_banks`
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
- [cognitive_memory.evidence](../../service/cognitive_memory/evidence/__init__.md)
- [cognitive_memory.governance.authority](../../service/cognitive_memory/governance/authority.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.memory.banks](../../service/cognitive_memory/memory/banks.md)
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

直接打开 [`service/tests/unit/test_cognitive_core.py`](../../../../service/tests/unit/test_cognitive_core.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
