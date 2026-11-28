# cognitive_memory.governance.schema_governance

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/schema_governance.py`](../../../../../service/src/cognitive_memory/governance/schema_governance.py) · 163 行 · hash `55f442d9bb26`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/schema_governance.md` |
| 源码路径 | `service/src/cognitive_memory/governance/schema_governance.py` |
| 模块 | `cognitive_memory.governance.schema_governance` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 163 |

## 2. 职责

Schema mutation governance — LearningProposal entry (P1.5).

confirm=True is never sufficient authorization by itself.
Persistent schema mutations require capability SCHEMA_MUTATION (or
SCHEMA_AUTO_EVOLUTION for low-risk auto paths).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_TRACE` | constant | 19 | `_TRACE = JudgmentTraceService()`  |
| `governance_traces` | function | 22 | `def governance_traces() -> JudgmentTraceService`  |
| `authorize_schema_mutation` | function | 26 | `def authorize_schema_mutation(db: Any, *, confirm: bool, preview: bool=False, operation: str='', actor: str='', risk_level: str='MEDIUM') -> dict[str, Any]` Unified authorization check for long-term schema mutations. |
| `proposal_payload` | function | 96 | `def proposal_payload(*, operation: str, target_schema_ids: list[str], reason: str='', risk_level: str='MEDIUM', evidence_refs: list[str] \| None=None, patch: dict[str, Any] \| None=None, payload: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `dump_audit_note` | function | 124 | `def dump_audit_note(auth: dict[str, Any]) -> str`  |
| `schema_transaction` | function | 128 | `def schema_transaction(fn)` Serialize proposal checks, schema writes, audit and idempotent receipt. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `functools`
- `functools.wraps`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.tracing.service](../tracing/service.md)

## 5. 被谁使用

- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.cognition.schema_evolution](../cognition/schema_evolution.md)
- [cognitive_memory.cognition.schema_network](../cognition/schema_network.md)
- [cognitive_memory.cognition.schema_ops](../cognition/schema_ops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/schema_governance.py`](../../../../../service/src/cognitive_memory/governance/schema_governance.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
