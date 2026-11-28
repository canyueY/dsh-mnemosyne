# cognitive_memory.cognition.consolidate

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/consolidate.py`](../../../../../service/src/cognitive_memory/cognition/consolidate.py) · 359 行 · hash `1006ed6e8e67`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/consolidate.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/consolidate.py` |
| 模块 | `cognitive_memory.cognition.consolidate` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 359 |

## 2. 职责

慢速通道：观察 → 情节候选（V1 规则版，可替换为 LLM）。

E10：会话原子 → 主题/项目派生摘要（规则版）；用途视图复用现有类型/元数据。
后台巩固默认关闭（待 E11 写保护）；可取消/暂停，不发布半成品，不改原始记录。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `BACKGROUND_CONSOLIDATION_ENABLED` | constant | 21 | `BACKGROUND_CONSOLIDATION_ENABLED = False`  |
| `enable_background_consolidation` | function | 24 | `def enable_background_consolidation(*, confirm_e11_protections: bool=False) -> bool` 仅在确认 E11 水位/fencing 可用后开启后台巩固。 |
| `_now` | function | 33 | `def _now() -> str`  |
| `consolidate_observation` | function | 37 | `def consolidate_observation(service: MemoryService, observation_id: str, *, write_guard: Callable[[], None] \| None=None) -> str \| None`  |
| `_negation_markers` | function | 128 | `def _negation_markers(text: str) -> list[str]`  |
| `build_session_utility_view` | function | 136 | `def build_session_utility_view(atoms: list[dict[str, Any]], *, allowed_ids: set[str] \| None=None) -> dict[str, Any]` 用途视图：复用现有字段，不新建七套库；摘要/图式/规则分开。 |
| `SessionConsolidationJob` | class | 207 | `class SessionConsolidationJob` 会话巩固任务：可暂停/取消；半成品不发布；不修改原始记录。 |
| `SessionConsolidationJob.__init__` | method | 210 | `def __init__(self, *, session_id: str, atoms: list[dict[str, Any]], allowed_input_ids: set[str] \| None=None, topic: str='') -> None`  |
| `SessionConsolidationJob.request_cancel` | method | 234 | `def request_cancel(self) -> None`  |
| `SessionConsolidationJob.request_pause` | method | 238 | `def request_pause(self) -> None`  |
| `SessionConsolidationJob.resume` | method | 242 | `def resume(self) -> None`  |
| `SessionConsolidationJob.run` | method | 248 | `def run(self, *, foreground_preempt: bool=False) -> dict[str, Any]`  |
| `SessionConsolidationJob._pack` | method | 323 | `def _pack(self, **kwargs: Any) -> dict[str, Any]`  |
| `consolidate_session` | function | 339 | `def consolidate_session(*, session_id: str, atoms: list[dict[str, Any]], allowed_input_ids: set[str] \| list[str] \| None=None, topic: str='', foreground_preempt: bool=False, job: SessionConsolidationJob \| None=None) -> dict[str, Any]` 会话巩固真实入口（规则摘要，非付费模型语义整合）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.governance.workspace`
- `cognitive_memory.governance.workspace.assert_workspace_authorized`
- `cognitive_memory.memory.shallow`
- `cognitive_memory.memory.shallow.is_external_perception`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `sqlite3`
- `threading`
- `typing`
- `typing.Any`
- `typing.Callable`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.governance.workspace](../governance/workspace.md)
- [cognitive_memory.memory.shallow](../memory/shallow.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_session_consolidation](../../../tests/unit/test_session_consolidation.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_session_consolidation](../../../tests/unit/test_session_consolidation.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_worker_fencing](../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/consolidate.py`](../../../../../service/src/cognitive_memory/cognition/consolidate.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
