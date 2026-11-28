# cognitive_memory.strategy.watermarks

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/strategy/watermarks.py`](../../../../../service/src/cognitive_memory/strategy/watermarks.py) · 135 行 · hash `9fb024a5d421`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/strategy/watermarks.md` |
| 源码路径 | `service/src/cognitive_memory/strategy/watermarks.py` |
| 模块 | `cognitive_memory.strategy.watermarks` |
| 分类 | `service/strategy` |
| 文档类型 | `service` |
| 行数 | 135 |

## 2. 职责

消费者水位与事件去重（E11）。

utility / co_retrieval 独立水位；效果写入与水位推进同事务。
崩溃窗口重放等价于单次成功。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CONSUMERS` | constant | 17 | `CONSUMERS = ('utility', 'co_retrieval')`  |
| `_now` | function | 20 | `def _now() -> str`  |
| `ConsumerWatermarkStore` | class | 24 | `class ConsumerWatermarkStore`  |
| `ConsumerWatermarkStore.__init__` | method | 25 | `def __init__(self, db: Database) -> None`  |
| `ConsumerWatermarkStore.get_watermark` | method | 29 | `def get_watermark(self, consumer: str, *, stream: str='default') -> int`  |
| `ConsumerWatermarkStore.apply_effect_with_watermark` | method | 39 | `def apply_effect_with_watermark(self, *, consumer: str, event_id: str, effect_payload: dict[str, Any], next_position: int, stream: str='default', crash_after_effect: bool=False, fencing_token: str \| None=None, expected_generation: int \| None=None) -> dict[str, Any]` 效果与水位同事务。crash_after_effect 模拟写效果后、推水位前崩溃 → 整体回滚。 |
| `ConsumerWatermarkStore.effect_count` | method | 128 | `def effect_count(self, consumer: str) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.assert_lease_writable`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.strategy.fencing](fencing.md)

## 5. 被谁使用

- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/strategy/watermarks.py`](../../../../../service/src/cognitive_memory/strategy/watermarks.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
