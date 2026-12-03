# cognitive_memory.claims

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/claims/__init__.py`](../../../../../service/src/cognitive_memory/claims/__init__.py) · 39 行 · hash `80715b8debbf`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/claims/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/claims/__init__.py` |
| 模块 | `cognitive_memory.claims` |
| 分类 | `service/claims` |
| 文档类型 | `service` |
| 行数 | 39 |

## 2. 职责

Mnemosyne 2.0 Claim package (P0.5+ / P2).

P0.5: AST v1 + rule parser. P2: ClaimStore persistence + lifecycle.

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.claims.ast`
- `cognitive_memory.claims.ast.AST_VERSION`
- `cognitive_memory.claims.ast.Atom`
- `cognitive_memory.claims.ast.ClaimAST`
- `cognitive_memory.claims.ast.Conditional`
- `cognitive_memory.claims.ast.Negation`
- `cognitive_memory.claims.ast.Temporal`
- `cognitive_memory.claims.ast.TemporalInterval`
- `cognitive_memory.claims.ast.Unresolved`
- `cognitive_memory.claims.lifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycle`
- `cognitive_memory.claims.lifecycle.ClaimLifecycleEngine`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalize_ast`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.ParseResult`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.ast](ast.md)
- [cognitive_memory.claims.lifecycle](lifecycle.md)
- [cognitive_memory.claims.normalize](normalize.md)
- [cognitive_memory.claims.parser](parser.md)
- [cognitive_memory.claims.store](store.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_answer_selection_adapter_e2e](../../../tests/contract/test_answer_selection_adapter_e2e.md)
- [contract.test_answer_selection_api](../../../tests/contract/test_answer_selection_api.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_claim_ast_parser](../../../tests/unit/test_claim_ast_parser.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p1_visibility_verification](../../../tests/unit/test_p1_visibility_verification.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p2_claim_store](../../../tests/unit/test_p2_claim_store.md)
- [unit.test_p2_shadow_replay](../../../tests/unit/test_p2_shadow_replay.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_cross_bank_claims](../../../tests/unit/test_p8_cross_bank_claims.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/claims/__init__.py`](../../../../../service/src/cognitive_memory/claims/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
