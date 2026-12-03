# cognitive_memory.evidence

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/evidence/__init__.py`](../../../../../service/src/cognitive_memory/evidence/__init__.py) · 40 行 · hash `19d7b213b1e6`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/evidence/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/evidence/__init__.py` |
| 模块 | `cognitive_memory.evidence` |
| 分类 | `service/evidence` |
| 文档类型 | `service` |
| 行数 | 40 |

## 2. 职责

Evidence Engine（E1.4 legacy + P3 Evidence objects）。

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.evidence.models`
- `cognitive_memory.evidence.models.EvidenceAttachIn`
- `cognitive_memory.evidence.models.EvidenceKind`
- `cognitive_memory.evidence.models.EvidenceRecord`
- `cognitive_memory.evidence.models.ValidationState`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.evidence.source_contract`
- `cognitive_memory.evidence.source_contract.Coverage`
- `cognitive_memory.evidence.source_contract.SourceRef`
- `cognitive_memory.evidence.source_contract.SourceRole`
- `cognitive_memory.evidence.source_contract.count_independent_supports`
- `cognitive_memory.evidence.source_contract.coverage_adequacy`
- `cognitive_memory.evidence.source_contract.normalize_coverage`
- `cognitive_memory.evidence.source_contract.normalize_source_ref`
- `cognitive_memory.evidence.store`
- `cognitive_memory.evidence.store.attach_evidence`
- `cognitive_memory.evidence.store.list_evidence_for_memory`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.evidence.derivation](derivation.md)
- [cognitive_memory.evidence.models](models.md)
- [cognitive_memory.evidence.object_store](object_store.md)
- [cognitive_memory.evidence.source_contract](source_contract.md)
- [cognitive_memory.evidence.store](store.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.core.service](../core/service.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [support](../../../tests/support.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/evidence/__init__.py`](../../../../../service/src/cognitive_memory/evidence/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
