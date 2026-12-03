# unit.test_p1_visibility_verification

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_p1_visibility_verification.py`](../../../../service/tests/unit/test_p1_visibility_verification.py) · 155 行 · hash `947c5da8e011`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_p1_visibility_verification.md` |
| 源码路径 | `service/tests/unit/test_p1_visibility_verification.py` |
| 模块 | `unit.test_p1_visibility_verification` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 155 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `VisibilityTests` | class | 17 | `class VisibilityTests`  |
| `VisibilityTests.test_allow_and_cross_bank_deny` | method | 18 | `def test_allow_and_cross_bank_deny(self) -> None`  |
| `VisibilityTests.test_evidence_invisible_blocks_verified_mark` | method | 26 | `def test_evidence_invisible_blocks_verified_mark(self) -> None`  |
| `VisibilityTests.test_and_justification_requires_full_parts` | method | 38 | `def test_and_justification_requires_full_parts(self) -> None`  |
| `VerificationTests` | class | 56 | `class VerificationTests`  |
| `VerificationTests.test_no_record_no_verified_status_object` | method | 57 | `def test_no_record_no_verified_status_object(self) -> None`  |
| `VerificationTests.test_submit_requires_auth_and_live_evidence` | method | 63 | `def test_submit_requires_auth_and_live_evidence(self) -> None`  |
| `VerificationTests.test_verified_record_validation` | method | 80 | `def test_verified_record_validation(self) -> None`  |
| `VerificationTests.test_expired_not_usable_as_verified` | method | 90 | `def test_expired_not_usable_as_verified(self) -> None`  |
| `VerificationTests.test_disputed_priority` | method | 98 | `def test_disputed_priority(self) -> None`  |
| `LifecycleTests` | class | 114 | `class LifecycleTests`  |
| `LifecycleTests.test_illegal_transition` | method | 115 | `def test_illegal_transition(self) -> None`  |
| `LifecycleTests.test_supported_to_verified` | method | 124 | `def test_supported_to_verified(self) -> None`  |
| `LifecycleTests.test_expired_not_rejected` | method | 134 | `def test_expired_not_rejected(self) -> None`  |
| `TraceTests` | class | 142 | `class TraceTests`  |
| `TraceTests.test_governance_traces_kept` | method | 143 | `def test_governance_traces_kept(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.lifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycleEngine`
- `cognitive_memory.security.context`
- `cognitive_memory.security.context.SecurityContext`
- `cognitive_memory.tracing.service`
- `cognitive_memory.tracing.service.JudgmentTraceService`
- `cognitive_memory.verification.engine`
- `cognitive_memory.verification.engine.VerificationEngine`
- `cognitive_memory.verification.models`
- `cognitive_memory.verification.models.VerificationRecord`
- `cognitive_memory.verification.models.VerificationStatus`
- `cognitive_memory.visibility.models`
- `cognitive_memory.visibility.models.VisibilityDecision`
- `cognitive_memory.visibility.service`
- `cognitive_memory.visibility.service.evaluate_visibility`
- `cognitive_memory.visibility.service.filter_and_justifications`
- `pydantic`
- `pydantic.ValidationError`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.lifecycle](../../service/cognitive_memory/claims/lifecycle.md)
- [cognitive_memory.security.context](../../service/cognitive_memory/security/context.md)
- [cognitive_memory.tracing.service](../../service/cognitive_memory/tracing/service.md)
- [cognitive_memory.verification.engine](../../service/cognitive_memory/verification/engine.md)
- [cognitive_memory.verification.models](../../service/cognitive_memory/verification/models.md)
- [cognitive_memory.visibility.models](../../service/cognitive_memory/visibility/models.md)
- [cognitive_memory.visibility.service](../../service/cognitive_memory/visibility/service.md)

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

直接打开 [`service/tests/unit/test_p1_visibility_verification.py`](../../../../service/tests/unit/test_p1_visibility_verification.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
