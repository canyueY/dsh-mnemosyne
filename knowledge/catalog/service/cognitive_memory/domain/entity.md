# cognitive_memory.domain.entity

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domain/entity.py`](../../../../../service/src/cognitive_memory/domain/entity.py) · 117 行 · hash `2f6395a6bb75`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domain/entity.md` |
| 源码路径 | `service/src/cognitive_memory/domain/entity.py` |
| 模块 | `cognitive_memory.domain.entity` |
| 分类 | `service/domain` |
| 文档类型 | `service` |
| 行数 | 117 |

## 2. 职责

Entity 最小面：统一命名实体，供检索/关联挂靠（非完整图谱）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ensure_entity_table` | function | 12 | `def ensure_entity_table(db: Any) -> None`  |
| `_now` | function | 31 | `def _now() -> str`  |
| `upsert_entity` | function | 37 | `def upsert_entity(db: Any, *, entity_id: str \| None=None, kind: str='concept', name: str='', metadata: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `list_entities` | function | 90 | `def list_entities(db: Any, *, limit: int=50) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.ids](../storage/ids.md)

## 5. 被谁使用

- [mnemosyne_clean_install_e62](../../../service-scripts/mnemosyne_clean_install_e62.md)
- [cognitive_memory.api.app](../api/app.md)

## 6. 契约事实

### 数据库表

- `entities`


## 7. 关联测试

- [service/tests/cognitive/fixtures/golden_samples.json](../../../tests/cognitive/fixtures/golden_samples.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [security.test_policy_enforcement](../../../tests/security/test_policy_enforcement.md)
- [unit.test_access_enforcement](../../../tests/unit/test_access_enforcement.md)
- [unit.test_agent_grants](../../../tests/unit/test_agent_grants.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domain/entity.py`](../../../../../service/src/cognitive_memory/domain/entity.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
