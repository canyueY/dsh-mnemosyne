# unit.test_cognitive_health_probes

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_cognitive_health_probes.py`](../../../../service/tests/unit/test_cognitive_health_probes.py) · 83 行 · hash `a33e028a3a67`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_cognitive_health_probes.md` |
| 源码路径 | `service/tests/unit/test_cognitive_health_probes.py` |
| 模块 | `unit.test_cognitive_health_probes` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 83 |

## 2. 职责

E08 AC29 / AC31：健康探针故障识别与 worker 未知。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `CognitiveHealthProbesTests` | class | 14 | `class CognitiveHealthProbesTests`  |
| `CognitiveHealthProbesTests.setUp` | method | 15 | `def setUp(self) -> None`  |
| `CognitiveHealthProbesTests.tearDown` | method | 20 | `def tearDown(self) -> None`  |
| `CognitiveHealthProbesTests.test_ac29` | method | 24 | `def test_ac29(self) -> None` API 可连但索引旧 → 相关维度 WARN/ERROR，不全绿，不破坏用户数据。 |
| `CognitiveHealthProbesTests.test_ac31` | method | 61 | `def test_ac31(self) -> None` 任务 pending 无 worker 回执 → PENDING/UNKNOWN，不把无报错当完成。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.tracing.health_probes`
- `cognitive_memory.tracing.health_probes.CognitiveHealthProbes`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.tracing.health_probes](../../service/cognitive_memory/tracing/health_probes.md)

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

直接打开 [`service/tests/unit/test_cognitive_health_probes.py`](../../../../service/tests/unit/test_cognitive_health_probes.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
