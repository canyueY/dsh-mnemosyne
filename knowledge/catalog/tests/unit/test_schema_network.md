# unit.test_schema_network

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_schema_network.py`](../../../../service/tests/unit/test_schema_network.py) · 122 行 · hash `02e4bcb3b379`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_schema_network.md` |
| 源码路径 | `service/tests/unit/test_schema_network.py` |
| 模块 | `unit.test_schema_network` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 122 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SchemaNetworkTests` | class | 23 | `class SchemaNetworkTests`  |
| `SchemaNetworkTests.setUp` | method | 24 | `def setUp(self) -> None`  |
| `SchemaNetworkTests.tearDown` | method | 30 | `def tearDown(self) -> None`  |
| `SchemaNetworkTests._mem` | method | 34 | `def _mem(self, text: str) -> str`  |
| `SchemaNetworkTests.test_split_merge_and_impact` | method | 45 | `def test_split_merge_and_impact(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.schema_network`
- `cognitive_memory.cognition.schema_network.impact_of_schema`
- `cognitive_memory.cognition.schema_network.merge_schemas`
- `cognitive_memory.cognition.schema_network.split_schema`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.ensure_default_capabilities`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.schema_network](../../service/cognitive_memory/cognition/schema_network.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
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

直接打开 [`service/tests/unit/test_schema_network.py`](../../../../service/tests/unit/test_schema_network.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
