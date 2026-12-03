# cognitive_memory.ingestion

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/ingestion/__init__.py`](../../../../../service/src/cognitive_memory/ingestion/__init__.py) · 13 行 · hash `144c5dda15e4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/ingestion/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/ingestion/__init__.py` |
| 模块 | `cognitive_memory.ingestion` |
| 分类 | `service/ingestion` |
| 文档类型 | `service` |
| 行数 | 13 |

## 2. 职责

Observation 统一入站（E1.3）。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.ingestion.normalize`
- `cognitive_memory.ingestion.normalize.normalize_observation`
- `cognitive_memory.ingestion.normalize.resolve_agent_id`
- `cognitive_memory.ingestion.pipeline`
- `cognitive_memory.ingestion.pipeline.coerce_long_term_status`
- `cognitive_memory.ingestion.pipeline.ingest_observation`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.ingestion.normalize](normalize.md)
- [cognitive_memory.ingestion.pipeline](pipeline.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.mcp.server](../mcp/server.md)
- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_identity_ingestion](../../../tests/unit/test_identity_ingestion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/ingestion/__init__.py`](../../../../../service/src/cognitive_memory/ingestion/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
