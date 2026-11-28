# cognitive_memory.cognition.session_checkpoint

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/session_checkpoint.py`](../../../../../service/src/cognitive_memory/cognition/session_checkpoint.py) · 493 行 · hash `a35f0a12415e`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/session_checkpoint.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/session_checkpoint.py` |
| 模块 | `cognitive_memory.cognition.session_checkpoint` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 493 |

## 2. 职责

会话账本 / ContextManifest / 任务 checkpoint（E06）。

宿主交付 ≠ 模型理解；助手口述完成 ≠ 执行验收成功。
外部效果未知 → reconcile_required，禁止盲重试。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `EXEC_PHASES` | constant | 18 | `EXEC_PHASES = ('prepared', 'requested', 'acknowledged', 'effect_confirmed', 'unknown', 'reconcile_required')`  |
| `_now` | function | 28 | `def _now() -> str`  |
| `_new_id` | function | 32 | `def _new_id(prefix: str) -> str`  |
| `stable_message_key` | function | 36 | `def stable_message_key(*, session_id: str, role: str, content: str, message_id: str \| None=None) -> str`  |
| `SessionLedger` | class | 51 | `class SessionLedger`  |
| `SessionLedger.__init__` | method | 52 | `def __init__(self, db: Database) -> None`  |
| `SessionLedger.record_message` | method | 58 | `def record_message(self, *, session_id: str, bank_id: str, role: str, content: str, message_id: str \| None=None, producer: str='host', metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `SessionLedger.record_delivery` | method | 114 | `def record_delivery(self, *, session_id: str, bank_id: str, card_id: str, payload: dict[str, Any] \| None=None) -> dict[str, Any]` 交付账本：宿主交付去重；交付≠理解。 |
| `SessionLedger.save_checkpoint` | method | 163 | `def save_checkpoint(self, *, session_id: str, bank_id: str, task_id: str \| None=None, goal: str='', constraints: list[str] \| None=None, verified_progress: list[dict[str, Any]] \| None=None, pending_questions: list[str] \| None=None, pending_external_operations: list[dict[str, Any]] \| None=None, delivered_cards: list[str] \| None=None, evidence_revisions: list[dict[str, Any]] \| None=None, assistant_claims: list[dict[str, Any]] \| None=None, metadata: dict[str, Any] \| None=None, checkpoint_id: str \| None=None, principal_banks: list[str] \| None=None) -> dict[str, Any]`  |
| `SessionLedger.get_checkpoint` | method | 302 | `def get_checkpoint(self, checkpoint_id: str, *, principal_banks: list[str] \| None=None, reauthorize: bool=True) -> dict[str, Any]`  |
| `SessionLedger._authority_source_revisions` | method | 360 | `def _authority_source_revisions(self, evidence_revisions: list[Any], *, bank_id: str) -> dict[str, str]` 主动查询权威来源当前修订（不只回显存盘字段）。 |
| `SessionLedger.resume_checkpoint` | method | 404 | `def resume_checkpoint(self, checkpoint_id: str, *, principal_banks: list[str] \| None=None, confirm_blind_retry: bool=False, current_source_revisions: dict[str, str] \| None=None) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `hashlib`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.evidence.derivation](../evidence/derivation.md)
- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/session_checkpoint.py`](../../../../../service/src/cognitive_memory/cognition/session_checkpoint.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
