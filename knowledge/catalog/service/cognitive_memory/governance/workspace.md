# cognitive_memory.governance.workspace

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/workspace.py`](../../../../../service/src/cognitive_memory/governance/workspace.py) · 150 行 · hash `92ae6ef81238`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/workspace.md` |
| 源码路径 | `service/src/cognitive_memory/governance/workspace.py` |
| 模块 | `cognitive_memory.governance.workspace` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 150 |

## 2. 职责

工作区读取授权（E01 AC04）。

未登记 allow_read 的 workspace 不得采集 / 注入 / 巩固。
授权读取 ≠ 自动 verified。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_WORKSPACE_ACTIONS` | constant | 16 | `_WORKSPACE_ACTIONS = frozenset({'capture', 'ingest', 'consolidate', 'export', 'train'})`  |
| `ensure_workspace_tables` | function | 19 | `def ensure_workspace_tables(db: Any) -> None`  |
| `_now` | function | 36 | `def _now() -> str`  |
| `extract_workspace_id` | function | 42 | `def extract_workspace_id(metadata: dict[str, Any] \| None) -> str \| None`  |
| `get_workspace_grant` | function | 51 | `def get_workspace_grant(db: Any, workspace_id: str) -> dict[str, Any] \| None`  |
| `grant_workspace_read` | function | 75 | `def grant_workspace_read(db: Any, workspace_id: str, *, allow_store: bool=True, allow_consolidate: bool=True, metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `assert_workspace_authorized` | function | 114 | `def assert_workspace_authorized(db: Any, metadata: dict[str, Any] \| None, *, action: str) -> dict[str, Any] \| None` 若 metadata 声明了 workspace_id，则必须已登记相应授权。 无 workspace_id 时保持兼容（不强制）；测试 AC04 通过显式 workspace_id 触发。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.PolicyDeniedError`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.policy](policy.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.ingestion.pipeline](../ingestion/pipeline.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 6. 契约事实

### 数据库表

- `workspace_grants`


## 7. 关联测试

- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/workspace.py`](../../../../../service/src/cognitive_memory/governance/workspace.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
