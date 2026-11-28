# cognitive_memory.ingestion.normalize

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/ingestion/normalize.py`](../../../../../service/src/cognitive_memory/ingestion/normalize.py) · 85 行 · hash `44e89b155b72`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/ingestion/normalize.md` |
| 源码路径 | `service/src/cognitive_memory/ingestion/normalize.py` |
| 模块 | `cognitive_memory.ingestion.normalize` |
| 分类 | `service/ingestion` |
| 文档类型 | `service` |
| 行数 | 85 |

## 2. 职责

Observation 入站归一化：附着 Identity，不自动升格长期 Memory。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `resolve_agent_id` | function | 22 | `def resolve_agent_id(*, explicit: str \| None, producer: str, metadata: dict[str, Any] \| None) -> str`  |
| `normalize_observation` | function | 41 | `def normalize_observation(body: ObservationIn, *, node_id: str='local-node', subject_id: str \| None=None) -> ObservationIn` 返回带 identity 元数据的 ObservationIn（不落库）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.ingestion](__init__.md)
- [cognitive_memory.ingestion.pipeline](pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/ingestion/normalize.py`](../../../../../service/src/cognitive_memory/ingestion/normalize.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
