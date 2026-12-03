# cognitive_memory.ingestion.pipeline

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/ingestion/pipeline.py`](../../../../../service/src/cognitive_memory/ingestion/pipeline.py) · 58 行 · hash `90802de17aae`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/ingestion/pipeline.md` |
| 源码路径 | `service/src/cognitive_memory/ingestion/pipeline.py` |
| 模块 | `cognitive_memory.ingestion.pipeline` |
| 分类 | `service/ingestion` |
| 文档类型 | `service` |
| 行数 | 58 |

## 2. 职责

统一 Observation 入站：外部输入必须先经此管道，不得直接写长期 ACTIVE。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ingest_observation` | function | 12 | `def ingest_observation(service: Any, body: ObservationIn, *, node_id: str='local-node', subject_id: str \| None=None) -> Observation` 归一化 Identity 后委托 MemoryService.capture_observation。 |
| `coerce_long_term_status` | function | 29 | `def coerce_long_term_status(*, memory_type: str, status: str, source_ids: list[str] \| None, metadata: dict[str, Any] \| None=None) -> tuple[str, dict[str, Any]]` 非 WORKING 且声称 ACTIVE、又无 Observation 证据时，强制降为 candidate。 Working 记忆允许 ACTIVE（对话快通道）。长期类型必须有 source_ids 证据链。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.Observation`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.governance.workspace`
- `cognitive_memory.governance.workspace.assert_workspace_authorized`
- `cognitive_memory.ingestion.normalize`
- `cognitive_memory.ingestion.normalize.normalize_observation`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.governance.workspace](../governance/workspace.md)
- [cognitive_memory.ingestion.normalize](normalize.md)

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.ingestion](__init__.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/ingestion/pipeline.py`](../../../../../service/src/cognitive_memory/ingestion/pipeline.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
