# cognitive_memory.domain.emotion

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domain/emotion.py`](../../../../../service/src/cognitive_memory/domain/emotion.py) · 254 行 · hash `1b4e8ae0d619`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domain/emotion.md` |
| 源码路径 | `service/src/cognitive_memory/domain/emotion.py` |
| 模块 | `cognitive_memory.domain.emotion` |
| 分类 | `service/domain` |
| 文档类型 | `service` |
| 行数 | 254 |

## 2. 职责

Mnemosyne 情绪元数据 schema v1（挂 metadata.mnemosyne，不另建个人 LT 库）。

强度 e_i ∈ [0,1] 与置信度 c_i ∈ [0,1] 必须分开。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SCHEMA_VERSION` | constant | 12 | `SCHEMA_VERSION = 1`  |
| `MODEL_VERSION` | constant | 13 | `MODEL_VERSION = 'mnemosyne.v1'`  |
| `BASE_EMOTIONS` | constant | 16 | `BASE_EMOTIONS = ('joy', 'sadness', 'anger', 'anxiety', 'fear', 'disappointment', 'shame', 'guilt', 'loneliness', 'relief', 'curiosity', 'affection')`  |
| `SOURCE_SELF_REPORT` | constant | 31 | `SOURCE_SELF_REPORT = 'self_report'`  |
| `SOURCE_DIRECT_OBS` | constant | 32 | `SOURCE_DIRECT_OBS = 'direct_observation'`  |
| `SOURCE_INFERENCE` | constant | 33 | `SOURCE_INFERENCE = 'model_inference'`  |
| `SOURCE_CONFIRMATION` | constant | 34 | `SOURCE_CONFIRMATION = 'later_confirmation'`  |
| `SOURCE_COUNTER` | constant | 35 | `SOURCE_COUNTER = 'counter_evidence'`  |
| `STATUS_PROVISIONAL` | constant | 37 | `STATUS_PROVISIONAL = 'provisional'`  |
| `STATUS_ACTIVE` | constant | 38 | `STATUS_ACTIVE = 'active'`  |
| `STATUS_SUPERSEDED` | constant | 39 | `STATUS_SUPERSEDED = 'superseded'`  |
| `STATUS_EPHEMERAL` | constant | 40 | `STATUS_EPHEMERAL = 'ephemeral'`  |
| `_now` | function | 43 | `def _now() -> str`  |
| `_clamp01` | function | 47 | `def _clamp01(v: Any, default: float=0.0) -> float`  |
| `_clamp_valence` | function | 55 | `def _clamp_valence(v: Any) -> float \| None`  |
| `empty_emotion_vector` | function | 65 | `def empty_emotion_vector() -> dict[str, float]`  |
| `empty_confidence_vector` | function | 69 | `def empty_confidence_vector() -> dict[str, float]`  |
| `normalize_emotion_state` | function | 73 | `def normalize_emotion_state(raw: dict[str, Any] \| None) -> dict[str, Any]` 规范化 EmotionState 逻辑对象。 |
| `attach_mnemosyne` | function | 120 | `def attach_mnemosyne(metadata: dict[str, Any] \| None, *, emotion_state: dict[str, Any] \| None=None, event: dict[str, Any] \| None=None, assessment: dict[str, Any] \| None=None) -> dict[str, Any]` 写回 metadata['mnemosyne']，保留其它字段。 |
| `get_mnemosyne` | function | 143 | `def get_mnemosyne(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `_POS` | constant | 150 | `_POS = frozenset({'joy', 'relief', 'affection', 'curiosity'})`  |
| `_NEG` | constant | 151 | `_NEG = frozenset({'sadness', 'anger', 'anxiety', 'fear', 'disappointment', 'shame', 'guilt', 'loneliness'})`  |
| `_dominant_from_state` | function | 165 | `def _dominant_from_state(state: dict[str, Any] \| None) -> str`  |
| `_valence_bucket` | function | 182 | `def _valence_bucket(label: str, state: dict[str, Any] \| None=None) -> str`  |
| `emotion_retrieval_score` | function | 199 | `def emotion_retrieval_score(metadata: dict[str, Any] \| None, *, query_emotion: dict[str, Any] \| None=None, query_behaviors: list[str] \| None=None, enable: bool=True) -> float` P5 检索重排附加分：1.0 中性；匹配情绪/行为上调，相反效价下调。不删除候选。 query_emotion 为空（查询无情绪信号）时不重排，返回 1.0。 记忆无 mnemosyne 时保持 1.0（不因缺情绪元数据被惩罚）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.cognition.emotion_assess](../cognition/emotion_assess.md)
- [cognitive_memory.cognition.emotion_extract](../cognition/emotion_extract.md)
- [cognitive_memory.cognition.emotion_patterns](../cognition/emotion_patterns.md)
- [cognitive_memory.core.service](../core/service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_p6_knowledge_value_rl](../../../tests/unit/test_p6_knowledge_value_rl.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domain/emotion.py`](../../../../../service/src/cognitive_memory/domain/emotion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
