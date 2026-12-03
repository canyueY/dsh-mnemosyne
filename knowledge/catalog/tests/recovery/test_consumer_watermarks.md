# recovery.test_consumer_watermarks

> 自动生成组件文档 · 源文件 [`service/tests/recovery/test_consumer_watermarks.py`](../../../../service/tests/recovery/test_consumer_watermarks.py) · 131 行 · hash `e06b2678deb6`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/recovery/test_consumer_watermarks.md` |
| 源码路径 | `service/tests/recovery/test_consumer_watermarks.py` |
| 模块 | `recovery.test_consumer_watermarks` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 131 |

## 2. 职责

E11 AC38–AC40：消费水位与 fencing（崩溃重放 / 独立水位 / 旧租约）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ConsumerWatermarkTests` | class | 14 | `class ConsumerWatermarkTests`  |
| `ConsumerWatermarkTests.setUp` | method | 15 | `def setUp(self) -> None`  |
| `ConsumerWatermarkTests.tearDown` | method | 21 | `def tearDown(self) -> None`  |
| `ConsumerWatermarkTests.test_ac38` | method | 25 | `def test_ac38(self) -> None` 效果写后水位前异常 → 整体回滚；重放等价一次。 |
| `ConsumerWatermarkTests.test_ac39` | method | 58 | `def test_ac39(self) -> None` utility 到 N，co_retrieval 到 M → 各用各水位，互不跳过/重复强化。 |
| `ConsumerWatermarkTests.test_ac40` | method | 93 | `def test_ac40(self) -> None` 旧 worker 暂停后新 worker 取租约 → 旧处理器真实产物写层 fencing 拒绝。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.strategy.fencing`
- `cognitive_memory.strategy.fencing.FencingError`
- `cognitive_memory.strategy.fencing.WorkerLeaseManager`
- `cognitive_memory.strategy.watermarks`
- `cognitive_memory.strategy.watermarks.ConsumerWatermarkStore`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.strategy.fencing](../../service/cognitive_memory/strategy/fencing.md)
- [cognitive_memory.strategy.watermarks](../../service/cognitive_memory/strategy/watermarks.md)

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

直接打开 [`service/tests/recovery/test_consumer_watermarks.py`](../../../../service/tests/recovery/test_consumer_watermarks.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
