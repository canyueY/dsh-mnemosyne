# cognitive_memory.fault.invariants

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/invariants.py`](../../../../../service/src/cognitive_memory/fault/invariants.py) · 49 行 · hash `116f3ebb9e45`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/invariants.md` |
| 源码路径 | `service/src/cognitive_memory/fault/invariants.py` |
| 模块 | `cognitive_memory.fault.invariants` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 49 |

## 2. 职责

Claim/lifecycle invariants for P7 earliest-deviation detection.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `check_claim_invariants` | function | 9 | `def check_claim_invariants(claim: dict[str, Any] \| None, *, evidence_n: int=0) -> dict[str, Any]` Return ok=False with violations when Claim state breaks hard rules. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.fault.pipeline](pipeline.md)
- [cognitive_memory.fault.validation](validation.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/invariants.py`](../../../../../service/src/cognitive_memory/fault/invariants.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
