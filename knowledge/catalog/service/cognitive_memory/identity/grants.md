# cognitive_memory.identity.grants

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/identity/grants.py`](../../../../../service/src/cognitive_memory/identity/grants.py) · 523 行 · hash `bad2ca30c925`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/identity/grants.md` |
| 源码路径 | `service/src/cognitive_memory/identity/grants.py` |
| 模块 | `cognitive_memory.identity.grants` |
| 分类 | `service/identity` |
| 文档类型 | `service` |
| 行数 | 523 |

## 2. 职责

同 Node 多 Agent 授权：权限 / Bank 范围 / 有效期 / 撤销 / 审计。

Node Bearer Token = 运维超管（不经 grant）。
Agent 须 agent_id + agent_token，且当前 grant 未撤销、未过期。
注册主体 ≠ 已授权（ENGINEERING_CONSTRAINTS）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AgentAccessError` | class | 24 | `class AgentAccessError`  |
| `AgentAccessError.__init__` | method | 25 | `def __init__(self, message: str, *, code: str='agent_denied')`  |
| `_now` | function | 30 | `def _now() -> datetime`  |
| `_now_s` | function | 34 | `def _now_s() -> str`  |
| `_parse_ts` | function | 38 | `def _parse_ts(value: str \| None) -> datetime \| None`  |
| `hash_token` | function | 47 | `def hash_token(token: str) -> str`  |
| `ensure_grant_tables` | function | 51 | `def ensure_grant_tables(db: Any) -> None` 迁移 008 已建表；此处幂等兜底（测试/旧库）。 |
| `AgentGrant` | class | 99 | `class AgentGrant`  |
| `AgentGrant.to_dict` | method | 112 | `def to_dict(self, *, include_hash: bool=False) -> dict[str, Any]`  |
| `AgentGrant.is_active` | method | 130 | `def is_active(self, *, now: datetime \| None=None) -> bool`  |
| `_row_to_grant` | function | 141 | `def _row_to_grant(row: Any) -> AgentGrant`  |
| `register_agent` | function | 169 | `def register_agent(db: Any, *, agent_id: str \| None=None, display_name: str='', metadata: dict[str, Any] \| None=None) -> dict[str, Any]` 仅登记主体；不发 token、不授权。 |
| `issue_grant` | function | 189 | `def issue_grant(db: Any, agent_id: str, *, permissions: list[str] \| None=None, banks: list[str] \| None=None, expires_in_sec: int \| None=86400 * 30, consent: dict[str, Any] \| None=None, rotate_token: bool=True) -> dict[str, Any]`  |
| `get_grant_by_id` | function | 277 | `def get_grant_by_id(db: Any, grant_id: str) -> AgentGrant \| None`  |
| `get_active_grant` | function | 284 | `def get_active_grant(db: Any, agent_id: str) -> AgentGrant \| None`  |
| `list_grants` | function | 304 | `def list_grants(db: Any, *, limit: int=200, agent_id: str \| None=None) -> list[dict[str, Any]]`  |
| `revoke_grant` | function | 324 | `def revoke_grant(db: Any, agent_id: str, *, reason: str='') -> dict[str, Any]`  |
| `authenticate_agent` | function | 360 | `def authenticate_agent(db: Any, agent_id: str, token: str) -> AgentGrant`  |
| `require_agent_access` | function | 402 | `def require_agent_access(db: Any, agent_id: str, token: str, *, permission: str, bank: str \| None=None, resource: str='', audit_deny: bool=True) -> AgentGrant`  |
| `audit` | function | 446 | `def audit(db: Any, *, agent_id: str, action: str, decision: str, resource: str='', detail: dict[str, Any] \| None=None) -> str`  |
| `list_audit` | function | 477 | `def list_audit(db: Any, *, agent_id: str \| None=None, limit: int=100) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.identity.grant_cache`
- `cognitive_memory.identity.grant_cache.DEFAULT_GRANT_CACHE`
- `cognitive_memory.identity.grant_cache.invalidate_grant_cache`
- `cognitive_memory.identity.models`
- `cognitive_memory.identity.models.PrincipalKind`
- `cognitive_memory.identity.models.PrincipalUpsert`
- `cognitive_memory.identity.store`
- `cognitive_memory.identity.store.get_principal`
- `cognitive_memory.identity.store.upsert_principal`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `dataclasses`
- `dataclasses.dataclass`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `hashlib`
- `json`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.identity.grant_cache](grant_cache.md)
- [cognitive_memory.identity.models](models.md)
- [cognitive_memory.identity.store](store.md)
- [cognitive_memory.storage.ids](../storage/ids.md)

## 5. 被谁使用

- [cognitive_memory.governance.access](../governance/access.md)
- [cognitive_memory.identity](__init__.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 6. 契约事实

### 数据库表

- `agent_audit`
- `agent_grants`


## 7. 关联测试

- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/identity/grants.py`](../../../../../service/src/cognitive_memory/identity/grants.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
