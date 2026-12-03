# unit.test_experience_loop

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_experience_loop.py`](../../../../service/tests/unit/test_experience_loop.py) · 119 行 · hash `42de0797a15c`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_experience_loop.md` |
| 源码路径 | `service/tests/unit/test_experience_loop.py` |
| 模块 | `unit.test_experience_loop` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 119 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ExperienceLoopTests` | class | 29 | `class ExperienceLoopTests`  |
| `ExperienceLoopTests.setUp` | method | 30 | `def setUp(self) -> None`  |
| `ExperienceLoopTests.tearDown` | method | 35 | `def tearDown(self) -> None`  |
| `ExperienceLoopTests._mem` | method | 39 | `def _mem(self, text: str, *, status=MemoryStatus.CANDIDATE) -> str`  |
| `ExperienceLoopTests.test_schema_evolution_modes` | method | 50 | `def test_schema_evolution_modes(self) -> None`  |
| `ExperienceLoopTests.test_classify_evolution` | method | 86 | `def test_classify_evolution(self) -> None`  |
| `ExperienceLoopTests.test_feedback_learning_distinguishes_sources` | method | 91 | `def test_feedback_learning_distinguishes_sources(self) -> None`  |
| `ExperienceLoopTests.test_semantic_space_is_optional_signal` | method | 107 | `def test_semantic_space_is_optional_signal(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.feedback_learning`
- `cognitive_memory.cognition.feedback_learning.OUTCOME`
- `cognitive_memory.cognition.feedback_learning.SELF_EVAL`
- `cognitive_memory.cognition.feedback_learning.USER_EXPLICIT`
- `cognitive_memory.cognition.feedback_learning.apply_feedback_learning`
- `cognitive_memory.cognition.feedback_learning.classify_feedback`
- `cognitive_memory.cognition.schema_evolution`
- `cognitive_memory.cognition.schema_evolution.ACCOMMODATION`
- `cognitive_memory.cognition.schema_evolution.ASSIMILATION`
- `cognitive_memory.cognition.schema_evolution.CONFLICT`
- `cognitive_memory.cognition.schema_evolution.classify_evolution`
- `cognitive_memory.cognition.schema_evolution.evolve_schema`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.retrieval.semantic`
- `cognitive_memory.retrieval.semantic.SemanticScorer`
- `cognitive_memory.retrieval.semantic.hashed_embedding`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.feedback_learning](../../service/cognitive_memory/cognition/feedback_learning.md)
- [cognitive_memory.cognition.schema_evolution](../../service/cognitive_memory/cognition/schema_evolution.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.retrieval.semantic](../../service/cognitive_memory/retrieval/semantic.md)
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

直接打开 [`service/tests/unit/test_experience_loop.py`](../../../../service/tests/unit/test_experience_loop.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
