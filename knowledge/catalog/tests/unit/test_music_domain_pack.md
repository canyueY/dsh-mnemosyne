# unit.test_music_domain_pack

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_music_domain_pack.py`](../../../../service/tests/unit/test_music_domain_pack.py) · 138 行 · hash `a2652d5c01ec`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_music_domain_pack.md` |
| 源码路径 | `service/tests/unit/test_music_domain_pack.py` |
| 模块 | `unit.test_music_domain_pack` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 138 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_PACK` | constant | 21 | `_PACK = Path(__file__).resolve().parents[1] / 'fixtures' / 'music_domain_pack.v1.json'`  |
| `_pack_path` | function | 23 | `def _pack_path() -> Path`  |
| `MusicDomainPackTests` | class | 27 | `class MusicDomainPackTests`  |
| `MusicDomainPackTests.setUp` | method | 28 | `def setUp(self) -> None`  |
| `MusicDomainPackTests.tearDown` | method | 33 | `def tearDown(self) -> None`  |
| `MusicDomainPackTests.test_load_and_register_idempotent` | method | 37 | `def test_load_and_register_idempotent(self) -> None`  |
| `MusicDomainPackTests.test_domain_gate_excludes_music_on_unrelated_query` | method | 52 | `def test_domain_gate_excludes_music_on_unrelated_query(self) -> None`  |
| `MusicDomainPackTests.test_domain_gate_keeps_music_on_intent` | method | 64 | `def test_domain_gate_keeps_music_on_intent(self) -> None`  |
| `MusicDomainPackTests.test_search_applies_domain_gate` | method | 75 | `def test_search_applies_domain_gate(self) -> None`  |
| `MusicDomainPackTests.test_music_instance_relations_saves_not_auto_likes` | method | 100 | `def test_music_instance_relations_saves_not_auto_likes(self) -> None`  |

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
- `cognitive_memory.domain.models.RelationKind`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domains.pack`
- `cognitive_memory.domains.pack.load_domain_pack`
- `cognitive_memory.domains.registrar`
- `cognitive_memory.domains.registrar.register_domain_pack`
- `cognitive_memory.domains.retrieval`
- `cognitive_memory.domains.retrieval.apply_domain_gate`
- `cognitive_memory.domains.retrieval.detect_music_intent`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.domains.pack](../../service/cognitive_memory/domains/pack.md)
- [cognitive_memory.domains.registrar](../../service/cognitive_memory/domains/registrar.md)
- [cognitive_memory.domains.retrieval](../../service/cognitive_memory/domains/retrieval.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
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

直接打开 [`service/tests/unit/test_music_domain_pack.py`](../../../../service/tests/unit/test_music_domain_pack.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
