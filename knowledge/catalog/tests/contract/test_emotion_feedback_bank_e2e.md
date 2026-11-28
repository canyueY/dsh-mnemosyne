# contract.test_emotion_feedback_bank_e2e

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_emotion_feedback_bank_e2e.py`](../../../../service/tests/contract/test_emotion_feedback_bank_e2e.py) · 112 行 · hash `dcc6d5d62447`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_emotion_feedback_bank_e2e.md` |
| 源码路径 | `service/tests/contract/test_emotion_feedback_bank_e2e.py` |
| 模块 | `contract.test_emotion_feedback_bank_e2e` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 112 |

## 2. 职责

Y4：情绪 shadow → 候选 → Bank 记忆 → 反馈 promote 抽样 E2E（加厚，非从零）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `EmotionFeedbackBankE2ETests` | class | 24 | `class EmotionFeedbackBankE2ETests`  |
| `EmotionFeedbackBankE2ETests.setUp` | method | 25 | `def setUp(self) -> None`  |
| `EmotionFeedbackBankE2ETests.tearDown` | method | 35 | `def tearDown(self) -> None`  |
| `EmotionFeedbackBankE2ETests.test_shadow_emotion_then_bank_feedback_promote` | method | 39 | `def test_shadow_emotion_then_bank_feedback_promote(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cognition.emotion_extract`
- `cognitive_memory.cognition.emotion_extract.extract_emotion_for_observation`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.FeedbackIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.domain.models.SourceKind`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cognition.emotion_extract](../../service/cognitive_memory/cognition/emotion_extract.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)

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

直接打开 [`service/tests/contract/test_emotion_feedback_bank_e2e.py`](../../../../service/tests/contract/test_emotion_feedback_bank_e2e.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
