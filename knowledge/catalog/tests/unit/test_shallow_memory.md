# unit.test_shallow_memory

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_shallow_memory.py`](../../../../service/tests/unit/test_shallow_memory.py) · 98 行 · hash `9f5d708ec205`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_shallow_memory.md` |
| 源码路径 | `service/tests/unit/test_shallow_memory.py` |
| 模块 | `unit.test_shallow_memory` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 98 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ShallowMemoryTests` | class | 14 | `class ShallowMemoryTests`  |
| `ShallowMemoryTests.setUp` | method | 15 | `def setUp(self)`  |
| `ShallowMemoryTests.tearDown` | method | 20 | `def tearDown(self)`  |
| `ShallowMemoryTests.capture` | method | 23 | `def capture(self, days=0, key=None)`  |
| `ShallowMemoryTests.test_exact_stage_boundaries` | method | 31 | `def test_exact_stage_boundaries(self)`  |
| `ShallowMemoryTests.test_capture_immediately_creates_provisional_and_replay_is_idempotent` | method | 36 | `def test_capture_immediately_creates_provisional_and_replay_is_idempotent(self)`  |
| `ShallowMemoryTests.test_periodic_extraction_and_archive_preserve_original` | method | 49 | `def test_periodic_extraction_and_archive_preserve_original(self)`  |
| `ShallowMemoryTests.test_selection_age_and_existing_verification_gate` | method | 61 | `def test_selection_age_and_existing_verification_gate(self)`  |
| `ShallowMemoryTests.test_policy_api_and_selection_confirmation` | method | 72 | `def test_policy_api_and_selection_confirmation(self)`  |
| `ShallowMemoryTests.test_verified_evidence_can_form_formal_long_term_and_clear_ttl` | method | 80 | `def test_verified_evidence_can_form_formal_long_term_and_clear_ttl(self)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.consolidate`
- `cognitive_memory.cognition.consolidate.consolidate_observation`
- `cognitive_memory.cognition.promote`
- `cognitive_memory.cognition.promote.maybe_promote`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.ConflictError`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.memory.shallow`
- `cognitive_memory.memory.shallow.maintain`
- `cognitive_memory.memory.shallow.policy`
- `cognitive_memory.memory.shallow.select`
- `cognitive_memory.memory.shallow.stage_at`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `tempfile`
- `unittest`
- `unittest.mock`
- `unittest.mock.patch`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.consolidate](../../service/cognitive_memory/cognition/consolidate.md)
- [cognitive_memory.cognition.promote](../../service/cognitive_memory/cognition/promote.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.memory.shallow](../../service/cognitive_memory/memory/shallow.md)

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

直接打开 [`service/tests/unit/test_shallow_memory.py`](../../../../service/tests/unit/test_shallow_memory.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
