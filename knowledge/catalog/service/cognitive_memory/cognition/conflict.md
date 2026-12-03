# cognitive_memory.cognition.conflict

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/cognition/conflict.py`](../../../../../service/src/cognitive_memory/cognition/conflict.py) · 47 行 · hash `90509d847023`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/cognition/conflict.md` |
| 源码路径 | `service/src/cognitive_memory/cognition/conflict.py` |
| 模块 | `cognitive_memory.cognition.conflict` |
| 分类 | `service/cognition` |
| 文档类型 | `service` |
| 行数 | 47 |

## 2. 职责

冲突保留策略（E2.2）：两侧均保留、可检索；用 contradicts 边连接。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `record_conflict` | function | 9 | `def record_conflict(service: Any, memory_id_a: str, memory_id_b: str, *, note: str='', confidence: float \| None=0.7) -> dict[str, Any]` 记录双向冲突边；不删除、不静默覆盖任一侧。 |
| `list_conflicts` | function | 44 | `def list_conflicts(service: Any, memory_id: str) -> list[dict[str, Any]]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/cognitive/fixtures/golden_samples.json](../../../tests/cognitive/fixtures/golden_samples.md)
- [cognitive.test_golden_samples](../../../tests/cognitive/test_golden_samples.md)
- [unit.test_audit_regressions](../../../tests/unit/test_audit_regressions.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_memory_service](../../../tests/unit/test_memory_service.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_p3_evidence_objects](../../../tests/unit/test_p3_evidence_objects.md)
- [unit.test_schema_gate](../../../tests/unit/test_schema_gate.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/cognition/conflict.py`](../../../../../service/src/cognitive_memory/cognition/conflict.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
