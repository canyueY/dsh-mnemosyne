# unit.test_schema_gate

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_schema_gate.py`](../../../../service/tests/unit/test_schema_gate.py) · 226 行 · hash `7f0c172b3788`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_schema_gate.md` |
| 源码路径 | `service/tests/unit/test_schema_gate.py` |
| 模块 | `unit.test_schema_gate` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 226 |

## 2. 职责

Mnemosyne 2.0：图式存储 / 发现 / Gate 硬锁 / P1.5 治理收口。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SchemaGateTests` | class | 38 | `class SchemaGateTests`  |
| `SchemaGateTests.setUp` | method | 39 | `def setUp(self) -> None`  |
| `SchemaGateTests.tearDown` | method | 45 | `def tearDown(self) -> None`  |
| `SchemaGateTests.test_gate_default_locked` | method | 49 | `def test_gate_default_locked(self) -> None`  |
| `SchemaGateTests.test_rl_and_value_stubs_locked` | method | 62 | `def test_rl_and_value_stubs_locked(self) -> None`  |
| `SchemaGateTests.test_schema_store_assimilate_accommodate` | method | 74 | `def test_schema_store_assimilate_accommodate(self) -> None`  |
| `SchemaGateTests.test_confirm_true_does_not_bypass_locked_apply` | method | 157 | `def test_confirm_true_does_not_bypass_locked_apply(self) -> None`  |
| `SchemaGateTests.test_discover_from_memories` | method | 185 | `def test_discover_from_memories(self) -> None`  |
| `SchemaGateTests.test_external_set_capability_does_not_auto_unlock_others` | method | 209 | `def test_external_set_capability_does_not_auto_unlock_others(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.schema_discovery`
- `cognitive_memory.cognition.schema_discovery.discover_schema_candidates`
- `cognitive_memory.cognition.schema_ops`
- `cognitive_memory.cognition.schema_ops.accommodate_schema`
- `cognitive_memory.cognition.schema_ops.apply_cognitive_change_plan`
- `cognitive_memory.cognition.schema_ops.assimilate_schema`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.CapabilityLockedError`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.governance.capability_gate.ensure_default_capabilities`
- `cognitive_memory.governance.capability_gate.list_capabilities`
- `cognitive_memory.governance.capability_gate.require_capability`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `cognitive_memory.governance.reinforcement_learning`
- `cognitive_memory.governance.reinforcement_learning.deploy_policy`
- `cognitive_memory.governance.reinforcement_learning.run_offline_training`
- `cognitive_memory.governance.value_system`
- `cognitive_memory.governance.value_system.analyze_value_conflict_basic`
- `cognitive_memory.governance.value_system.run_advanced_value_evaluation`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.schema_discovery](../../service/cognitive_memory/cognition/schema_discovery.md)
- [cognitive_memory.cognition.schema_ops](../../service/cognitive_memory/cognition/schema_ops.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.governance.capability_gate](../../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.governance.reinforcement_learning](../../service/cognitive_memory/governance/reinforcement_learning.md)
- [cognitive_memory.governance.value_system](../../service/cognitive_memory/governance/value_system.md)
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

直接打开 [`service/tests/unit/test_schema_gate.py`](../../../../service/tests/unit/test_schema_gate.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
