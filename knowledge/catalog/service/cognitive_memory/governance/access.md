# cognitive_memory.governance.access

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/access.py`](../../../../../service/src/cognitive_memory/governance/access.py) · 251 行 · hash `28f166e4da55`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/access.md` |
| 源码路径 | `service/src/cognitive_memory/governance/access.py` |
| 模块 | `cognitive_memory.governance.access` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 251 |

## 2. 职责

统一访问执法：Node Bearer（运维超管）或 Agent grant（范围权限）。

字段 ≠ 执法：memory CRUD 必须经本模块；硬删另受 capability_gate 约束。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AccessContext` | class | 23 | `class AccessContext`  |
| `AccessContext.is_node_admin` | method | 31 | `def is_node_admin(self) -> bool`  |
| `AccessContext.to_security_context` | method | 34 | `def to_security_context(self, *, default_bank: str='personal')` Map AccessContext → SecurityContext for Claim visibility. |
| `_extract_bearer` | function | 58 | `def _extract_bearer(authorization: str \| None, x_memory_token: str \| None) -> str \| None`  |
| `resolve_access` | function | 66 | `def resolve_access(request: Request, *, permission: str, bank: str \| None=None, resource: str='', allow_node: bool=True, require_capability_id: str \| None=None) -> AccessContext` Header：Bearer node_token；或 X-Agent-Id + X-Agent-Token（有 Agent 头则必须过 grant）。 |
| `make_access_dep` | function | 146 | `def make_access_dep(*, permission: str, resource: str='', require_capability_id: str \| None=None)`  |
| `enforce_object_scope` | function | 182 | `def enforce_object_scope(request: Request, access: AccessContext, body: dict) -> None` One boundary for object IDs, indirect inputs and requested bank scopes. |
| `recheck_write_access` | function | 243 | `def recheck_write_access(db, access)` Called under the mutation transaction, after any request dependency work. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.CapabilityLockedError`
- `cognitive_memory.governance.capability_gate.require_capability`
- `cognitive_memory.identity.grants`
- `cognitive_memory.identity.grants.AgentAccessError`
- `cognitive_memory.identity.grants.get_grant_by_id`
- `cognitive_memory.identity.grants.require_agent_access`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.security.disclosure`
- `cognitive_memory.security.disclosure.opaque_not_found`
- `dataclasses`
- `dataclasses.dataclass`
- `fastapi`
- `fastapi.HTTPException`
- `fastapi.Header`
- `fastapi.Request`
- `json`
- `secrets`
- `typing`
- `typing.Literal`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](capability_gate.md)
- [cognitive_memory.identity.grants](../identity/grants.md)
- [cognitive_memory.security.context](../security/context.md)
- [cognitive_memory.security.disclosure](../security/disclosure.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.governance](__init__.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_node_config](../../../tests/unit/test_node_config.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/access.py`](../../../../../service/src/cognitive_memory/governance/access.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
