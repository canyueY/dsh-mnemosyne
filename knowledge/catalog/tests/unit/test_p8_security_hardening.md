# unit.test_p8_security_hardening

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p8_security_hardening.py`](../../../../service/tests/unit/test_p8_security_hardening.py) · 199 行 · hash `07f5a31a9bda`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p8_security_hardening.md` |
| 源码路径 | `service/tests/unit/test_p8_security_hardening.py` |
| 模块 | `unit.test_p8_security_hardening` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 199 |

## 2. 职责

Task-book P8: inference leak, grant-cache revoke, delete cascade chain.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `InferenceLeakTests` | class | 30 | `class InferenceLeakTests`  |
| `InferenceLeakTests.test_cross_bank_deny_hides_existence_and_text` | method | 31 | `def test_cross_bank_deny_hides_existence_and_text(self) -> None`  |
| `InferenceLeakTests.test_partial_redacts_verification_and_content` | method | 44 | `def test_partial_redacts_verification_and_content(self) -> None`  |
| `GrantCacheRevokeTests` | class | 65 | `class GrantCacheRevokeTests`  |
| `GrantCacheRevokeTests.setUp` | method | 66 | `def setUp(self) -> None`  |
| `GrantCacheRevokeTests.tearDown` | method | 72 | `def tearDown(self) -> None`  |
| `GrantCacheRevokeTests.test_revoke_drops_cache_immediately` | method | 77 | `def test_revoke_drops_cache_immediately(self) -> None`  |
| `GrantCacheRevokeTests.test_grant_cache_ttl_unit` | method | 97 | `def test_grant_cache_ttl_unit(self) -> None`  |
| `DeleteCascadeChainTests` | class | 105 | `class DeleteCascadeChainTests`  |
| `DeleteCascadeChainTests.setUp` | method | 106 | `def setUp(self) -> None`  |
| `DeleteCascadeChainTests.tearDown` | method | 112 | `def tearDown(self) -> None`  |
| `DeleteCascadeChainTests.test_forget_propagates_knowledge_strategy_experience` | method | 116 | `def test_forget_propagates_knowledge_strategy_experience(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.core.service`
- `cognitive_memory.core.service.MemoryService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.events.bus`
- `cognitive_memory.events.bus.EventBus`
- `cognitive_memory.identity`
- `cognitive_memory.identity.grant_cache`
- `cognitive_memory.identity.grant_cache.DEFAULT_GRANT_CACHE`
- `cognitive_memory.identity.grant_cache.GrantCache`
- `cognitive_memory.identity.grants`
- `cognitive_memory.identity.grants.AgentAccessError`
- `cognitive_memory.identity.issue_grant`
- `cognitive_memory.identity.register_agent`
- `cognitive_memory.identity.require_agent_access`
- `cognitive_memory.identity.revoke_grant`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.security.disclosure`
- `cognitive_memory.security.disclosure.assert_no_existence_signal`
- `cognitive_memory.security.disclosure.claim_visible_to_principal`
- `cognitive_memory.security.disclosure.opaque_not_found`
- `cognitive_memory.security.disclosure.redact_claim_for_visibility`
- `cognitive_memory.security.disclosure.response_leaks_secret`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.visibility.models`
- `cognitive_memory.visibility.models.VisibilityDecision`
- `json`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.core.service](../../service/cognitive_memory/core/service.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.events.bus](../../service/cognitive_memory/events/bus.md)
- [cognitive_memory.identity](../../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.identity.grant_cache](../../service/cognitive_memory/identity/grant_cache.md)
- [cognitive_memory.identity.grants](../../service/cognitive_memory/identity/grants.md)
- [cognitive_memory.security.context](../../service/cognitive_memory/security/context.md)
- [cognitive_memory.security.disclosure](../../service/cognitive_memory/security/disclosure.md)
- [cognitive_memory.storage.db](../../service/cognitive_memory/storage/db.md)
- [cognitive_memory.visibility.models](../../service/cognitive_memory/visibility/models.md)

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

直接打开 [`service/tests/unit/test_p8_security_hardening.py`](../../../../service/tests/unit/test_p8_security_hardening.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
