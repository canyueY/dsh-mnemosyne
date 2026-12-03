# cognitive_memory.security.disclosure

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/security/disclosure.py`](../../../../../service/src/cognitive_memory/security/disclosure.py) · 107 行 · hash `c6c7c0f28bff`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/security/disclosure.md` |
| 源码路径 | `service/src/cognitive_memory/security/disclosure.py` |
| 模块 | `cognitive_memory.security.disclosure` |
| 分类 | `service/security` |
| 文档类型 | `service` |
| 行数 | 107 |

## 2. 职责

P8 inference-leak guards: deny paths must not disclose Claim text / existence.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `opaque_not_found` | function | 19 | `def opaque_not_found(*, resource: str='resource') -> dict[str, Any]` Return a body that never encodes whether the object exists. |
| `claim_visible_to_principal` | function | 24 | `def claim_visible_to_principal(principal: SecurityContext, *, claim_id: str, bank_id: str, evidence_visible: bool=True) -> dict[str, Any]` Pre-retrieval visibility gate. DENY → existence_disclosed=False. |
| `redact_claim_for_visibility` | function | 57 | `def redact_claim_for_visibility(pack: dict[str, Any], *, visible_fields: list[str], denied_fields: list[str]) -> dict[str, Any]` Strip denied fields so PARTIAL responses cannot leak verification/content. |
| `response_leaks_secret` | function | 91 | `def response_leaks_secret(body: Any, secret: str) -> bool` True if serialized response contains the secret Claim text (inference leak). |
| `assert_no_existence_signal` | function | 102 | `def assert_no_existence_signal(vis_pack: dict[str, Any]) -> bool` DENY must keep existence_disclosed=False. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.visibility.models`
- `cognitive_memory.visibility.models.VisibilityDecision`
- `cognitive_memory.visibility.service`
- `cognitive_memory.visibility.service.evaluate_visibility`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.security.context](context.md)
- [cognitive_memory.visibility.models](../visibility/models.md)
- [cognitive_memory.visibility.service](../visibility/service.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.governance.access](../governance/access.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/security/disclosure.py`](../../../../../service/src/cognitive_memory/security/disclosure.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
