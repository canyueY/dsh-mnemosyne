# cognitive_memory.domains.pack

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domains/pack.py`](../../../../../service/src/cognitive_memory/domains/pack.py) · 84 行 · hash `4aa84d6d9857`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domains/pack.md` |
| 源码路径 | `service/src/cognitive_memory/domains/pack.py` |
| 模块 | `cognitive_memory.domains.pack` |
| 分类 | `service/domains` |
| 文档类型 | `service` |
| 行数 | 84 |

## 2. 职责

Domain pack load / validate (declarative JSON).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `DomainPackError` | class | 12 | `class DomainPackError`  |
| `DomainPackError.__init__` | method | 13 | `def __init__(self, message: str, *, code: str='invalid_domain_pack')`  |
| `DomainPack` | class | 19 | `class DomainPack`  |
| `DomainPack.schema_ids` | method | 34 | `def schema_ids(self) -> list[str]`  |
| `load_domain_pack` | function | 43 | `def load_domain_pack(path: Path \| str) -> DomainPack`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `json`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.domains](__init__.md)
- [cognitive_memory.domains.registrar](registrar.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [contract.test_emotion_feedback_bank_e2e](../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [contract.test_storage_provider_boundary](../../../tests/contract/test_storage_provider_boundary.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [unit.test_answer_selection](../../../tests/unit/test_answer_selection.md)
- [unit.test_attributed_feedback_learning](../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_change_plan](../../../tests/unit/test_change_plan.md)
- [unit.test_claim_temporal](../../../tests/unit/test_claim_temporal.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p2_claim_matrix](../../../tests/unit/test_p2_claim_matrix.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)
- [unit.test_spatiotemporal_p2_p5](../../../tests/unit/test_spatiotemporal_p2_p5.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domains/pack.py`](../../../../../service/src/cognitive_memory/domains/pack.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
