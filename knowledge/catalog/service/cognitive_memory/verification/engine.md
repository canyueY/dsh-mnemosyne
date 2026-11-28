# cognitive_memory.verification.engine

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/verification/engine.py`](../../../../../service/src/cognitive_memory/verification/engine.py) · 175 行 · hash `b503482f8bdd`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/verification/engine.md` |
| 源码路径 | `service/src/cognitive_memory/verification/engine.py` |
| 模块 | `cognitive_memory.verification.engine` |
| 分类 | `service/verification` |
| 文档类型 | `service` |
| 行数 | 175 |

## 2. 职责

VerificationEngine — sole authority to submit Verified (P1 in-memory).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 17 | `def _now() -> str`  |
| `VerificationEngine` | class | 21 | `class VerificationEngine` In-memory engine for P1 contract tests; P2 will persist records. |
| `VerificationEngine.__init__` | method | 24 | `def __init__(self) -> None`  |
| `VerificationEngine.assess` | method | 28 | `def assess(self, *, claim_id: str, evidence_refs: list[str] \| None=None, counterevidence_refs: list[str] \| None=None, evidence_valid: bool=True, authorized: bool=True, claim_version: int=1, policy_version: str='verification.v1') -> VerificationResult`  |
| `VerificationEngine.submit_verified` | method | 72 | `def submit_verified(self, *, claim_id: str, evidence_refs: list[str], actor: str, authorized: bool=True, evidence_still_valid: bool=True, claim_version: int=1, counterevidence_refs: list[str] \| None=None, policy_version: str='verification.v1', valid_until: str \| None=None, security_context: dict[str, Any] \| None=None) -> dict[str, Any]` Transactional-style re-check at submit time (anti-TOCTOU). |
| `VerificationEngine.get_latest` | method | 131 | `def get_latest(self, claim_id: str) -> VerificationRecord \| None`  |
| `VerificationEngine.mark_expired` | method | 137 | `def mark_expired(self, record_id: str) -> VerificationRecord \| None`  |
| `VerificationEngine.lifecycle_from_layers` | method | 146 | `def lifecycle_from_layers(*, parse_status: str, evidence_status: str, verification_status: str) -> str` Map parse/evidence/verification → lifecycle (P1 table). |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.verification.models`
- `cognitive_memory.verification.models.VerificationRecord`
- `cognitive_memory.verification.models.VerificationResult`
- `cognitive_memory.verification.models.VerificationStatus`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `secrets`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.verification.models](models.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.verification](__init__.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_engine](../../../tests/unit/test_migration_engine.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/verification/engine.py`](../../../../../service/src/cognitive_memory/verification/engine.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
