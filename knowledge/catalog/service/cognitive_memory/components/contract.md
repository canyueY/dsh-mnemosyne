# cognitive_memory.components.contract

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/components/contract.py`](../../../../../service/src/cognitive_memory/components/contract.py) · 165 行 · hash `a75be2a968d9`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/components/contract.md` |
| 源码路径 | `service/src/cognitive_memory/components/contract.py` |
| 模块 | `cognitive_memory.components.contract` |
| 分类 | `service/components` |
| 文档类型 | `service` |
| 行数 | 165 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `UnauthorizedComponentError` | class | 10 | `class UnauthorizedComponentError`  |
| `UnauthorizedComponentError.__init__` | method | 11 | `def __init__(self, message: str, *, code: str='component_unauthorized')`  |
| `_now` | function | 16 | `def _now() -> str`  |
| `ComponentManifest` | class | 21 | `class ComponentManifest`  |
| `ComponentManifest.to_dict` | method | 30 | `def to_dict(self) -> dict[str, Any]`  |
| `ComponentRegistry` | class | 42 | `class ComponentRegistry` 进程内注册表：register 仅登记；authorize 才授予权限。 |
| `ComponentRegistry.__init__` | method | 45 | `def __init__(self) -> None`  |
| `ComponentRegistry.register` | method | 50 | `def register(self, manifest: ComponentManifest) -> dict[str, Any]`  |
| `ComponentRegistry.authorize` | method | 60 | `def authorize(self, component_id: str, *, permissions: list[str] \| None=None, banks: list[str] \| None=None) -> dict[str, Any]`  |
| `ComponentRegistry.require` | method | 85 | `def require(self, component_id: str, permission: str, *, bank: str \| None=None) -> None`  |
| `ComponentRegistry.is_authorized` | method | 111 | `def is_authorized(self, component_id: str) -> bool`  |
| `ComponentRegistry.snapshot` | method | 114 | `def snapshot(self) -> dict[str, Any]`  |
| `ensure_component_tables` | function | 127 | `def ensure_component_tables(db: Any) -> None` 可选持久化表（迁移未强制；供后续安装器用）。 |
| `persist_register` | function | 145 | `def persist_register(db: Any, manifest: ComponentManifest) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.components](__init__.md)
- [cognitive_memory.components.manager](manager.md)
- [cognitive_memory.components.manifest](manifest.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 6. 契约事实

### 数据库表

- `component_registry`


## 7. 关联测试

- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/components/contract.py`](../../../../../service/src/cognitive_memory/components/contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
