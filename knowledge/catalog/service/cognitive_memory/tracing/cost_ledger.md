# cognitive_memory.tracing.cost_ledger

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tracing/cost_ledger.py`](../../../../../service/src/cognitive_memory/tracing/cost_ledger.py) · 424 行 · hash `a9ecd1402e3b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tracing/cost_ledger.md` |
| 源码路径 | `service/src/cognitive_memory/tracing/cost_ledger.py` |
| 模块 | `cognitive_memory.tracing.cost_ledger` |
| 分类 | `service/tracing` |
| 文档类型 | `service` |
| 行数 | 424 |

## 2. 职责

UsageLedger：调用级成本账本（E07）。

meter_scope: host | node | embedding | retry
measurement: measured | estimated | unknown
预留 ≠ 回执 ≠ 最终费用；unknown 不转零；零 Node 成本 ≠ 总成本零。
同 correlation/attempt/provider/meter_scope 去重；retry attempt 可区分。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `METER_SCOPES` | constant | 19 | `METER_SCOPES = ('host', 'node', 'embedding', 'retry')`  |
| `MEASUREMENTS` | constant | 20 | `MEASUREMENTS = ('measured', 'estimated', 'unknown')`  |
| `_now` | function | 29 | `def _now() -> str`  |
| `_new_id` | function | 33 | `def _new_id() -> str`  |
| `stable_usage_key` | function | 37 | `def stable_usage_key(*, correlation_id: str, attempt: int, provider: str, meter_scope: str, kind: str='receipt', unit_key: str='') -> str`  |
| `_normalize_measurement` | function | 52 | `def _normalize_measurement(value: str \| None, *, amount: float \| None) -> str`  |
| `UsageLedger` | class | 61 | `class UsageLedger`  |
| `UsageLedger.__init__` | method | 62 | `def __init__(self, db: Database, *, limits: dict[str, Any] \| None=None) -> None`  |
| `UsageLedger.reserve` | method | 67 | `def reserve(self, *, correlation_id: str, attempt: int=1, provider: str='node', meter_scope: str='node', estimated_cost: float \| None=None, unit_key: str='', metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `UsageLedger.record_receipt` | method | 118 | `def record_receipt(self, *, correlation_id: str, attempt: int=1, provider: str='node', meter_scope: str='node', amount: float \| None=None, measurement: str \| None=None, success: bool \| None=None, unit_key: str='', metadata: dict[str, Any] \| None=None) -> dict[str, Any]` 入账回执。结果未知的付费调用不得因重试伪造一次成功计费。 |
| `UsageLedger.record_host_usage_missing` | method | 197 | `def record_host_usage_missing(self, *, correlation_id: str, attempt: int=1) -> dict[str, Any]` 宿主未提供 usage → 显式 unknown，不转零。 |
| `UsageLedger.check_and_enter` | method | 210 | `def check_and_enter(self, *, correlation_id: str, call_kind: str='external', attempt: int=1, provider: str='node', meter_scope: str='node', duration_ms_so_far: float=0.0, retrieval_round: int \| None=None) -> dict[str, Any]` 正常链路入口：超额则拒绝/降级并给原因（不只是写字段）。 |
| `UsageLedger._usage_counters` | method | 289 | `def _usage_counters(self, correlation_id: str) -> dict[str, Any]`  |
| `UsageLedger.cost_report` | method | 321 | `def cost_report(self, *, correlation_id: str) -> dict[str, Any]`  |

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
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.answer_selection](../cognition/answer_selection.md)
- [cognitive_memory.tracing](__init__.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tracing/cost_ledger.py`](../../../../../service/src/cognitive_memory/tracing/cost_ledger.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
