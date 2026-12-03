# cognitive_memory.cognition.emotion_assess

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/emotion_assess.py`](../../../../../service/src/cognitive_memory/cognition/emotion_assess.py) · 147 行 · hash `0d4f9ab331ef`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/emotion_assess.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/emotion_assess.py` |
| 模块 | `cognitive_memory.cognition.emotion_assess` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 147 |

## 2. 职责

P2：情绪—行为关联评估（E/T/P/A）。S 不是因果概率。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `DEFAULT_WEIGHTS` | constant | 11 | `DEFAULT_WEIGHTS = {'E': 0.3, 'T': 0.2, 'P': 0.3, 'A': 0.2}`  |
| `_peak_emotion_evidence` | function | 14 | `def _peak_emotion_evidence(state: dict[str, Any] \| None) -> tuple[float, float, str]` 返回 (强度峰值, 置信峰值, 主导情绪)。 |
| `assess_emotion_behavior` | function | 32 | `def assess_emotion_behavior(*, emotion_state: dict[str, Any] \| None, behaviors: list[str], content: str='', has_individual_pattern: bool=False, pattern_match: float \| None=None, weights: dict[str, float] \| None=None, method_version: str=MODEL_VERSION) -> dict[str, Any]` 产出关联评估。缺证据时不得输出强关联。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.emotion`
- `cognitive_memory.domain.emotion.MODEL_VERSION`
- `cognitive_memory.domain.emotion.SOURCE_SELF_REPORT`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.emotion](../domain/emotion.md)

## 5. 被谁使用

- [cognitive_memory.cognition.emotion_extract](emotion_extract.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/emotion_assess.py`](../../../../../service/src/cognitive_memory/cognition/emotion_assess.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
