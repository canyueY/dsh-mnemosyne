# cognitive_memory.cognition.execution_receipts

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/execution_receipts.py`](../../../../../service/src/cognitive_memory/cognition/execution_receipts.py) · 384 行 · hash `7e39a8d48223`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/execution_receipts.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/execution_receipts.py` |
| 模块 | `cognitive_memory.cognition.execution_receipts` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 384 |

## 2. 职责

Action / ExecutionReceipt / Outcome（E12）。

计划、配置保存、运行采用、执行确认、效果观察分别记账。
真实执行权留给宿主/执行器；FakeExecutor 仅协议验收。
效果未知不写 task_success=true；版本不匹配拒绝 apply/rollback。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `PHASES` | constant | 18 | `PHASES = ('planned', 'saved', 'adopted', 'execution_confirmed', 'effect_observed', 'reconcile_required', 'rolled_back')`  |
| `_now` | function | 29 | `def _now() -> str`  |
| `_new_id` | function | 33 | `def _new_id(prefix: str) -> str`  |
| `ExecutionReceiptStore` | class | 37 | `class ExecutionReceiptStore`  |
| `ExecutionReceiptStore.__init__` | method | 38 | `def __init__(self, db: Database) -> None`  |
| `ExecutionReceiptStore.plan_action` | method | 42 | `def plan_action(self, *, actor: str, bank_id: str, capability: str, payload: dict[str, Any], expected_state_version: int, correlation_id: str \| None=None, idempotency_key: str \| None=None) -> dict[str, Any]`  |
| `ExecutionReceiptStore.save_config` | method | 90 | `def save_config(self, proposal_id: str) -> dict[str, Any]`  |
| `ExecutionReceiptStore.adopt_runtime` | method | 93 | `def adopt_runtime(self, proposal_id: str) -> dict[str, Any]` 运行采用与配置保存分开；仅 saved 不能算 execution_success。 |
| `ExecutionReceiptStore.confirm_execution` | method | 97 | `def confirm_execution(self, proposal_id: str, *, receipt_source: str='executor', observed_at: str \| None=None) -> dict[str, Any]`  |
| `ExecutionReceiptStore.observe_effect` | method | 114 | `def observe_effect(self, proposal_id: str, *, outcome: str, details: dict[str, Any] \| None=None) -> dict[str, Any]` outcome: success\|failure\|unknown。unknown 不得永久改偏好/verified。 |
| `ExecutionReceiptStore.apply` | method | 143 | `def apply(self, proposal_id: str, *, current_state_version: int, mutator: Callable[[dict[str, Any]], dict[str, Any]] \| None=None) -> dict[str, Any]`  |
| `ExecutionReceiptStore.rollback` | method | 192 | `def rollback(self, proposal_id: str, *, current_state_version: int, expected_rollback_version: int) -> dict[str, Any]` 回滚也需要版本前置条件，不能覆盖后续合法更改。 |
| `ExecutionReceiptStore.get_action` | method | 231 | `def get_action(self, proposal_id: str) -> dict[str, Any]`  |
| `ExecutionReceiptStore._advance` | method | 275 | `def _advance(self, proposal_id: str, *, to_phase: str, extra_receipt: dict[str, Any] \| None=None, outcome: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `FakeExecutor` | class | 306 | `class FakeExecutor` 隔离假执行器：preview/apply/verify/reconcile/rollback，不触发真实平台操作。 |
| `FakeExecutor.__init__` | method | 309 | `def __init__(self, store: ExecutionReceiptStore) -> None`  |
| `FakeExecutor.state_version` | method | 315 | `def state_version(self) -> int`  |
| `FakeExecutor.preview` | method | 318 | `def preview(self, *, actor: str, bank_id: str, capability: str, payload: dict[str, Any]) -> dict[str, Any]`  |
| `FakeExecutor.apply` | method | 328 | `def apply(self, proposal_id: str) -> dict[str, Any]`  |
| `FakeExecutor.adopt` | method | 348 | `def adopt(self, proposal_id: str) -> dict[str, Any]`  |
| `FakeExecutor.verify_execution` | method | 354 | `def verify_execution(self, proposal_id: str) -> dict[str, Any]`  |
| `FakeExecutor.observe` | method | 357 | `def observe(self, proposal_id: str, outcome: str) -> dict[str, Any]`  |
| `FakeExecutor.reconcile` | method | 360 | `def reconcile(self, proposal_id: str) -> dict[str, Any]`  |
| `FakeExecutor.rollback` | method | 375 | `def rollback(self, proposal_id: str, *, expected_version: int \| None=None) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `typing.Callable`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [cognitive_memory.api.app](../api/app.md)
- [unit.test_execution_receipts](../../../tests/unit/test_execution_receipts.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_execution_receipts](../../../tests/unit/test_execution_receipts.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/execution_receipts.py`](../../../../../service/src/cognitive_memory/cognition/execution_receipts.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
