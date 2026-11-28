# cognitive_memory.identity

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/identity/__init__.py`](../../../../../service/src/cognitive_memory/identity/__init__.py) · 41 行 · hash `a03bfa25b041`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/identity/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/identity/__init__.py` |
| 模块 | `cognitive_memory.identity` |
| 分类 | `service/identity` |
| 文档类型 | `service` |
| 行数 | 41 |

## 2. 职责

单 Node Identity：主体登记 + 多 Agent 授权/撤销/审计。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.identity.grants`
- `cognitive_memory.identity.grants.AgentAccessError`
- `cognitive_memory.identity.grants.AgentGrant`
- `cognitive_memory.identity.grants.authenticate_agent`
- `cognitive_memory.identity.grants.issue_grant`
- `cognitive_memory.identity.grants.list_audit`
- `cognitive_memory.identity.grants.list_grants`
- `cognitive_memory.identity.grants.register_agent`
- `cognitive_memory.identity.grants.require_agent_access`
- `cognitive_memory.identity.grants.revoke_grant`
- `cognitive_memory.identity.models`
- `cognitive_memory.identity.models.Principal`
- `cognitive_memory.identity.models.PrincipalKind`
- `cognitive_memory.identity.models.PrincipalUpsert`
- `cognitive_memory.identity.store`
- `cognitive_memory.identity.store.ensure_default_principals`
- `cognitive_memory.identity.store.get_principal`
- `cognitive_memory.identity.store.list_principals`
- `cognitive_memory.identity.store.upsert_principal`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.identity.grants](grants.md)
- [cognitive_memory.identity.models](models.md)
- [cognitive_memory.identity.store](store.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/identity/__init__.py`](../../../../../service/src/cognitive_memory/identity/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
