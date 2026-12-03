# unit.test_spatiotemporal_p2_p5

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_spatiotemporal_p2_p5.py`](../../../../service/tests/unit/test_spatiotemporal_p2_p5.py) · 137 行 · hash `c980198a5ff9`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_spatiotemporal_p2_p5.md` |
| 源码路径 | `service/tests/unit/test_spatiotemporal_p2_p5.py` |
| 模块 | `unit.test_spatiotemporal_p2_p5` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 137 |

## 2. 职责

P2–P5：变化检测、关系、重新评估、模式扫描。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SpatiotemporalP2P5Tests` | class | 26 | `class SpatiotemporalP2P5Tests`  |
| `SpatiotemporalP2P5Tests.setUp` | method | 27 | `def setUp(self) -> None`  |
| `SpatiotemporalP2P5Tests.tearDown` | method | 32 | `def tearDown(self) -> None`  |
| `SpatiotemporalP2P5Tests.test_p2_change_detect_dry_run_and_candidates` | method | 36 | `def test_p2_change_detect_dry_run_and_candidates(self) -> None`  |
| `SpatiotemporalP2P5Tests.test_p2_classify_negation` | method | 68 | `def test_p2_classify_negation(self) -> None`  |
| `SpatiotemporalP2P5Tests.test_p3_link_and_context_relation` | method | 72 | `def test_p3_link_and_context_relation(self) -> None`  |
| `SpatiotemporalP2P5Tests.test_p4_reevaluate_lists_expired` | method | 96 | `def test_p4_reevaluate_lists_expired(self) -> None`  |
| `SpatiotemporalP2P5Tests.test_p5_pattern_scan_cross_day` | method | 114 | `def test_p5_pattern_scan_cross_day(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.change_detect`
- `cognitive_memory.cognition.change_detect.classify_change`
- `cognitive_memory.cognition.change_detect.detect_changes_for_observation`
- `cognitive_memory.cognition.persistence`
- `cognitive_memory.cognition.persistence.scan_persistence_patterns`
- `cognitive_memory.cognition.reevaluate`
- `cognitive_memory.cognition.reevaluate.run_reevaluation`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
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

- [cognitive_memory.cognition.change_detect](../../service/cognitive_memory/cognition/change_detect.md)
- [cognitive_memory.cognition.persistence](../../service/cognitive_memory/cognition/persistence.md)
- [cognitive_memory.cognition.reevaluate](../../service/cognitive_memory/cognition/reevaluate.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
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

直接打开 [`service/tests/unit/test_spatiotemporal_p2_p5.py`](../../../../service/tests/unit/test_spatiotemporal_p2_p5.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
