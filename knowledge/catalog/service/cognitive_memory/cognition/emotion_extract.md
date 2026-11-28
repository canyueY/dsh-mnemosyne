# cognitive_memory.cognition.emotion_extract

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/emotion_extract.py`](../../../../../service/src/cognitive_memory/cognition/emotion_extract.py) · 318 行 · hash `4b0c53abd69b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/emotion_extract.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/emotion_extract.py` |
| 模块 | `cognitive_memory.cognition.emotion_extract` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 318 |

## 2. 职责

P1：从观察文本提取复合情绪候选（默认 shadow，不写正式 LT）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_BEHAVIOR_HINTS` | constant | 48 | `_BEHAVIOR_HINTS = (('(不回了\|已读不回\|中断\|挂断\|不想(再)?说了)', 'withdrawal'), ('(反复确认\|再确认一下\|真的吗\|你确定)', 'repeated_confirmation'), ('(拒绝\|不要\|别说了\|闭嘴)', 'rejection'))`  |
| `_valence_from_vector` | function | 55 | `def _valence_from_vector(vec: dict[str, float]) -> float`  |
| `extract_emotion_from_text` | function | 71 | `def extract_emotion_from_text(content: str) -> dict[str, Any]` 规则提取：区分自述与推断；强度与置信度分开。 |
| `extract_emotion_for_observation` | function | 169 | `def extract_emotion_for_observation(service: MemoryService, observation_id: str, *, shadow_only: bool=True, write_enabled: bool=False, min_confidence: float=0.35) -> dict[str, Any]` 对单条观察做情绪提取；默认只写候选审计 / 观察 metadata，不升格 LT。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.emotion_assess`
- `cognitive_memory.cognition.emotion_assess.assess_emotion_behavior`
- `cognitive_memory.cognition.emotion_patterns`
- `cognitive_memory.cognition.emotion_patterns.lookup_pattern_match`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.emotion`
- `cognitive_memory.domain.emotion.MODEL_VERSION`
- `cognitive_memory.domain.emotion.SOURCE_DIRECT_OBS`
- `cognitive_memory.domain.emotion.SOURCE_INFERENCE`
- `cognitive_memory.domain.emotion.SOURCE_SELF_REPORT`
- `cognitive_memory.domain.emotion.STATUS_EPHEMERAL`
- `cognitive_memory.domain.emotion.STATUS_PROVISIONAL`
- `cognitive_memory.domain.emotion.attach_mnemosyne`
- `cognitive_memory.domain.emotion.normalize_emotion_state`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `json`
- `re`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.emotion_assess](emotion_assess.md)
- [cognitive_memory.cognition.emotion_patterns](emotion_patterns.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.emotion](../domain/emotion.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.storage.ids](../storage/ids.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/emotion_extract.py`](../../../../../service/src/cognitive_memory/cognition/emotion_extract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
