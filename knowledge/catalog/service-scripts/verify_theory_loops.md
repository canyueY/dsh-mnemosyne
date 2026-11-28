# verify_theory_loops

> 自动生成组件文档 · 源文件 [`service/scripts/verify_theory_loops.py`](../../../service/scripts/verify_theory_loops.py) · 66 行 · hash `5e7c9ad38dc3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/verify_theory_loops.md` |
| 源码路径 | `service/scripts/verify_theory_loops.py` |
| 模块 | `verify_theory_loops` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 66 |

## 2. 职责

Repeatable synthetic acceptance in a temporary Bank; never opens a user Bank.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `main` | function | 18 | `def main()`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.loop_models`
- `cognitive_memory.cognition.loop_models.CognitiveTask`
- `cognitive_memory.cognition.loop_models.ExecutableRule`
- `cognitive_memory.cognition.loop_models.LearningProposal`
- `cognitive_memory.cognition.loop_models.ValidationSuite`
- `cognitive_memory.cognition.loops`
- `cognitive_memory.cognition.loops.CognitiveLoops`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.set_capability_level`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.loop_models](../service/cognitive_memory/cognition/loop_models.md)
- [cognitive_memory.cognition.loops](../service/cognitive_memory/cognition/loops.md)
- [cognitive_memory.domain.models](../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.object_store](../service/cognitive_memory/evidence/object_store.md)
- [cognitive_memory.governance.capability_gate](../service/cognitive_memory/governance/capability_gate.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/verify_theory_loops.py`](../../../service/scripts/verify_theory_loops.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
