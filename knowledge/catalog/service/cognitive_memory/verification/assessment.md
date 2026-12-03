# cognitive_memory.verification.assessment

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/verification/assessment.py`](../../../../../service/src/cognitive_memory/verification/assessment.py) · 68 行 · hash `96f71a537434`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/verification/assessment.md` |
| 源码路径 | `service/src/cognitive_memory/verification/assessment.py` |
| 模块 | `cognitive_memory.verification.assessment` |
| 分类 | `service/verification` |
| 文档类型 | `service` |
| 行数 | 68 |

## 2. 职责

Database-backed evidence assessment; caller booleans are never proof.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `POLICY_VERSION` | constant | 5 | `POLICY_VERSION = 'verification.v2'`  |
| `assess_evidence` | function | 8 | `def assess_evidence(db, claim, refs, *, principal=None)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.evidence.object_store](../evidence/object_store.md)

## 5. 被谁使用

- [cognitive_memory.claims.store](../claims/store.md)
- [cognitive_memory.cognition.loops](../cognition/loops.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.evidence.object_store](../evidence/object_store.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/verification/assessment.py`](../../../../../service/src/cognitive_memory/verification/assessment.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
