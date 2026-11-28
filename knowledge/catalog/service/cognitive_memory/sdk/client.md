# cognitive_memory.sdk.client

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/sdk/client.py`](../../../../../service/src/cognitive_memory/sdk/client.py) · 220 行 · hash `009e90b51eea`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/sdk/client.md` |
| 源码路径 | `service/src/cognitive_memory/sdk/client.py` |
| 模块 | `cognitive_memory.sdk.client` |
| 分类 | `service/sdk` |
| 文档类型 | `service` |
| 行数 | 220 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MnemosyneClientError` | class | 7 | `class MnemosyneClientError`  |
| `MnemosyneClientError.__init__` | method | 8 | `def __init__(self, message: str, *, status_code: int \| None=None, body: Any=None)`  |
| `_Session` | class | 14 | `class _Session`  |
| `_Session.request` | method | 15 | `def request(self, method: str, url: str, **kwargs: Any) -> Any`  |
| `_Session.close` | method | 17 | `def close(self) -> None`  |
| `MnemosyneClient` | class | 20 | `class MnemosyneClient` REST 薄封装：认证 → 观察 → 检索 → 反馈 → 失效。不依赖 DSH。 ``session`` 可注入 FastAPI ``TestClient`` 或 ``httpx.Client``。 |
| `MnemosyneClient.__init__` | method | 26 | `def __init__(self, base_url: str, token: str, *, timeout: float=30.0, api_prefix: str='/api/v1', session: Any \| None=None)`  |
| `MnemosyneClient.close` | method | 53 | `def close(self) -> None`  |
| `MnemosyneClient.__enter__` | method | 62 | `def __enter__(self) -> 'MnemosyneClient'`  |
| `MnemosyneClient.__exit__` | method | 65 | `def __exit__(self, *args: Any) -> None`  |
| `MnemosyneClient._url` | method | 68 | `def _url(self, path: str) -> str`  |
| `MnemosyneClient._request` | method | 72 | `def _request(self, method: str, path: str, **kwargs: Any) -> Any`  |
| `MnemosyneClient.health` | method | 96 | `def health(self) -> dict[str, Any]`  |
| `MnemosyneClient.health_probes` | method | 99 | `def health_probes(self, *, include_write_probe: bool=False, write_probe_namespace: str \| None=None) -> dict[str, Any]`  |
| `MnemosyneClient.health_explain` | method | 110 | `def health_explain(self, *, subject: str='health', ref_id: str \| None=None) -> dict[str, Any]`  |
| `MnemosyneClient.observe` | method | 116 | `def observe(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.propose` | method | 119 | `def propose(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.search` | method | 122 | `def search(self, query: str, **extra: Any) -> dict[str, Any]`  |
| `MnemosyneClient.feedback` | method | 126 | `def feedback(self, memory_id: str, *, useful: bool \| None=None, incorrect: bool \| None=None, note: str='', feedback_kind: str='unclassified') -> dict[str, Any]`  |
| `MnemosyneClient.forget` | method | 148 | `def forget(self, memory_id: str, *, hard: bool=False) -> dict[str, Any]`  |
| `MnemosyneClient.contract` | method | 155 | `def contract(self) -> dict[str, Any]`  |
| `MnemosyneClient.select_answer` | method | 158 | `def select_answer(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.record_session_message` | method | 161 | `def record_session_message(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.record_session_delivery` | method | 164 | `def record_session_delivery(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.save_session_checkpoint` | method | 167 | `def save_session_checkpoint(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.get_session_checkpoint` | method | 170 | `def get_session_checkpoint(self, checkpoint_id: str) -> dict[str, Any]`  |
| `MnemosyneClient.resume_session_checkpoint` | method | 173 | `def resume_session_checkpoint(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.record_usage_receipt` | method | 176 | `def record_usage_receipt(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.usage_report` | method | 179 | `def usage_report(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.plan_execution` | method | 182 | `def plan_execution(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.execution_save` | method | 185 | `def execution_save(self, proposal_id: str) -> dict[str, Any]`  |
| `MnemosyneClient.execution_adopt` | method | 188 | `def execution_adopt(self, proposal_id: str) -> dict[str, Any]`  |
| `MnemosyneClient.execution_confirm` | method | 191 | `def execution_confirm(self, proposal_id: str) -> dict[str, Any]`  |
| `MnemosyneClient.execution_observe` | method | 194 | `def execution_observe(self, proposal_id: str, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.run_cognitive_task` | method | 197 | `def run_cognitive_task(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.register_validation_suite` | method | 200 | `def register_validation_suite(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.record_cognitive_result` | method | 203 | `def record_cognitive_result(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.propose_learning_update` | method | 206 | `def propose_learning_update(self, payload: dict[str, Any]) -> dict[str, Any]`  |
| `MnemosyneClient.evaluate_learning_update` | method | 209 | `def evaluate_learning_update(self, update_id: str) -> dict[str, Any]`  |
| `MnemosyneClient.apply_learning_update` | method | 212 | `def apply_learning_update(self, update_id: str, *, confirm: bool=False) -> dict[str, Any]`  |
| `MnemosyneClient.rollback_learning_update` | method | 215 | `def rollback_learning_update(self, update_id: str, *, confirm: bool=False) -> dict[str, Any]`  |
| `MnemosyneClient.record_profile_hypothesis` | method | 218 | `def record_profile_hypothesis(self, payload: dict[str, Any]) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `httpx`
- `typing`
- `typing.Any`
- `typing.Protocol`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [verify_memory_continuity](../../../service-scripts/verify_memory_continuity.md)
- [cognitive_memory.sdk](__init__.md)
- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_execution_outcome_e2e](../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [contract.test_dsh_adapter_thin_e2e](../../../tests/contract/test_dsh_adapter_thin_e2e.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_execution_outcome_e2e](../../../tests/contract/test_execution_outcome_e2e.md)
- [contract.test_external_agent](../../../tests/contract/test_external_agent.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_mem0_inspired_bank_search](../../../tests/unit/test_mem0_inspired_bank_search.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/sdk/client.py`](../../../../../service/src/cognitive_memory/sdk/client.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
