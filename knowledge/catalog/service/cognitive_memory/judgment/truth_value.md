# cognitive_memory.judgment.truth_value

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/judgment/truth_value.py`](../../../../../service/src/cognitive_memory/judgment/truth_value.py) · 37 行 · hash `a2cff7feeff3`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/judgment/truth_value.md` |
| 源码路径 | `service/src/cognitive_memory/judgment/truth_value.py` |
| 模块 | `cognitive_memory.judgment.truth_value` |
| 分类 | `service/judgment` |
| 文档类型 | `service` |
| 行数 | 37 |

## 2. 职责

Strong Kleene three-valued logic.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `TruthValue` | class | 9 | `class TruthValue`  |
| `tv_and` | function | 15 | `def tv_and(a: TruthValue, b: TruthValue) -> TruthValue`  |
| `tv_or` | function | 23 | `def tv_or(a: TruthValue, b: TruthValue) -> TruthValue`  |
| `tv_not` | function | 31 | `def tv_not(a: TruthValue) -> TruthValue`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `enum`
- `enum.Enum`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.judgment](__init__.md)
- [cognitive_memory.tms.engine](../tms/engine.md)
- [cognitive_memory.tms.schema_bridge](../tms/schema_bridge.md)
- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_judgment_contracts](../../../tests/unit/test_judgment_contracts.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/judgment/truth_value.py`](../../../../../service/src/cognitive_memory/judgment/truth_value.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
