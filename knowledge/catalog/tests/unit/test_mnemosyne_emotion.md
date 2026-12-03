# unit.test_mnemosyne_emotion

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_mnemosyne_emotion.py`](../../../../service/tests/unit/test_mnemosyne_emotion.py) · 286 行 · hash `d5c25f32cdba`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_mnemosyne_emotion.md` |
| 源码路径 | `service/tests/unit/test_mnemosyne_emotion.py` |
| 模块 | `unit.test_mnemosyne_emotion` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 286 |

## 2. 职责

Mnemosyne P1–P5：复合情绪、E/T/P/A、shadow、propose、模式、检索重排。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MnemosyneEmotionTests` | class | 35 | `class MnemosyneEmotionTests`  |
| `MnemosyneEmotionTests.setUp` | method | 36 | `def setUp(self) -> None`  |
| `MnemosyneEmotionTests.tearDown` | method | 47 | `def tearDown(self) -> None`  |
| `MnemosyneEmotionTests.test_intensity_confidence_separate` | method | 51 | `def test_intensity_confidence_separate(self) -> None`  |
| `MnemosyneEmotionTests.test_compound_emotions` | method | 61 | `def test_compound_emotions(self) -> None`  |
| `MnemosyneEmotionTests.test_no_strong_without_evidence` | method | 69 | `def test_no_strong_without_evidence(self) -> None`  |
| `MnemosyneEmotionTests.test_pattern_unknown_caps_moderate_not_weak` | method | 74 | `def test_pattern_unknown_caps_moderate_not_weak(self) -> None`  |
| `MnemosyneEmotionTests.test_shadow_extract_no_active_memory` | method | 91 | `def test_shadow_extract_no_active_memory(self) -> None`  |
| `MnemosyneEmotionTests.test_write_strong_proposes_candidate_only` | method | 110 | `def test_write_strong_proposes_candidate_only(self) -> None`  |
| `MnemosyneEmotionTests.test_emotion_retrieval_score_match_and_conflict` | method | 155 | `def test_emotion_retrieval_score_match_and_conflict(self) -> None`  |
| `MnemosyneEmotionTests.test_p5_search_rerank_boosts_matching_emotion` | method | 189 | `def test_p5_search_rerank_boosts_matching_emotion(self) -> None`  |
| `MnemosyneEmotionTests.test_emotion_pattern_scan` | method | 258 | `def test_emotion_pattern_scan(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.emotion_assess`
- `cognitive_memory.cognition.emotion_assess.assess_emotion_behavior`
- `cognitive_memory.cognition.emotion_extract`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_for_observation`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_from_text`
- `cognitive_memory.cognition.emotion_patterns`
- `cognitive_memory.cognition.emotion_patterns.scan_emotion_behavior_patterns`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.emotion`
- `cognitive_memory.domain.emotion.SOURCE_SELF_REPORT`
- `cognitive_memory.domain.emotion.emotion_retrieval_score`
- `cognitive_memory.domain.emotion.normalize_emotion_state`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.emotion_assess](../../service/cognitive_memory/cognition/emotion_assess.md)
- [cognitive_memory.cognition.emotion_extract](../../service/cognitive_memory/cognition/emotion_extract.md)
- [cognitive_memory.cognition.emotion_patterns](../../service/cognitive_memory/cognition/emotion_patterns.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.emotion](../../service/cognitive_memory/domain/emotion.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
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

直接打开 [`service/tests/unit/test_mnemosyne_emotion.py`](../../../../service/tests/unit/test_mnemosyne_emotion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
