# cognitive_memory.domain.spatiotemporal

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domain/spatiotemporal.py`](../../../../../service/src/cognitive_memory/domain/spatiotemporal.py) · 264 行 · hash `212f6b6a6d41`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domain/spatiotemporal.md` |
| 源码路径 | `service/src/cognitive_memory/domain/spatiotemporal.py` |
| 模块 | `cognitive_memory.domain.spatiotemporal` |
| 分类 | `service/domain` |
| 文档类型 | `service` |
| 行数 | 264 |

## 2. 职责

时空元数据 schema v1（挂在 metadata.spatiotemporal，不另建库）。

约定：
- 缺省字段保持 unknown / 省略，禁止臆造精确时间或位置。
- occurredAt ≠ recordedAt：前者是事件/状态时间，后者是系统记录时间。
- spatial.validUntil 已结束 → 历史位置，不得在 mode=current 中当成当前位置。
- expires_at（记忆列）或 temporal.validUntil 到期 → 降权，不自动删除。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SCHEMA_VERSION` | constant | 16 | `SCHEMA_VERSION = 1`  |
| `TEMPORAL_KINDS` | constant | 18 | `TEMPORAL_KINDS = frozenset({'event', 'state', 'habit', 'preference', 'plan', 'relationship', 'knowledge', 'unknown'})`  |
| `TEMPORAL_STATUS` | constant | 21 | `TEMPORAL_STATUS = frozenset({'active', 'inactive', 'completed', 'superseded', 'uncertain', 'unknown'})`  |
| `TIME_PRECISION` | constant | 24 | `TIME_PRECISION = frozenset({'exact', 'day', 'week', 'month', 'approximate', 'unknown'})`  |
| `SPATIAL_KINDS` | constant | 27 | `SPATIAL_KINDS = frozenset({'geographic', 'building', 'room', 'area', 'object', 'virtual_scene', 'social_space', 'unknown'})`  |
| `SPATIAL_PRECISION` | constant | 39 | `SPATIAL_PRECISION = frozenset({'exact', 'approximate', 'semantic', 'unknown'})`  |
| `_now_iso` | function | 42 | `def _now_iso() -> str`  |
| `parse_ts` | function | 46 | `def parse_ts(raw: Any) -> datetime \| None`  |
| `_clamp_str` | function | 67 | `def _clamp_str(v: Any, n: int=120) -> str \| None`  |
| `_enum` | function | 74 | `def _enum(v: Any, allowed: frozenset[str], default: str) -> str`  |
| `_clip01` | function | 79 | `def _clip01(v: Any) -> float \| None`  |
| `normalize_temporal` | function | 89 | `def normalize_temporal(raw: dict[str, Any] \| None, *, occurred_at: str \| None=None, recorded_at: str \| None=None, kind_hint: str \| None=None) -> dict[str, Any]`  |
| `normalize_spatial` | function | 126 | `def normalize_spatial(raw: dict[str, Any] \| None) -> dict[str, Any] \| None`  |
| `attach_spatiotemporal` | function | 150 | `def attach_spatiotemporal(metadata: dict[str, Any] \| None, *, occurred_at: str \| None=None, recorded_at: str \| None=None, kind_hint: str \| None=None, source_kind: str \| None=None) -> dict[str, Any]` 规范化并写回 metadata['spatiotemporal']；保留其它字段。 |
| `get_spatiotemporal` | function | 193 | `def get_spatiotemporal(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `is_temporally_expired` | function | 200 | `def is_temporally_expired(metadata: dict[str, Any] \| None, *, expires_at: str \| None=None, now: datetime \| None=None) -> bool` 记忆列 expires_at 或 temporal.validUntil 已过 → 视为时间过期（仍可查历史）。 |
| `is_historical_space` | function | 218 | `def is_historical_space(metadata: dict[str, Any] \| None, *, now: datetime \| None=None) -> bool` 空间锚点 validUntil 已过 → 历史位置，不是当前位置。 |
| `spatiotemporal_score` | function | 230 | `def spatiotemporal_score(metadata: dict[str, Any] \| None, *, expires_at: str \| None=None, mode: str='current', now: datetime \| None=None) -> float` 检索重排附加分：1.0 正常，越小越靠后。不删除候选。 |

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

- [cognitive_memory.cognition.change_detect](../cognition/change_detect.md)
- [cognitive_memory.cognition.emotion_patterns](../cognition/emotion_patterns.md)
- [cognitive_memory.cognition.persistence](../cognition/persistence.md)
- [cognitive_memory.cognition.reevaluate](../cognition/reevaluate.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.retrieval.scoring](../retrieval/scoring.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_spatiotemporal_p1](../../../tests/unit/test_spatiotemporal_p1.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domain/spatiotemporal.py`](../../../../../service/src/cognitive_memory/domain/spatiotemporal.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
