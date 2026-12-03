# unit.test_retrieval_fusion

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_retrieval_fusion.py`](../../../../service/tests/unit/test_retrieval_fusion.py) · 162 行 · hash `49f216094ee5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_retrieval_fusion.md` |
| 源码路径 | `service/tests/unit/test_retrieval_fusion.py` |
| 模块 | `unit.test_retrieval_fusion` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 162 |

## 2. 职责

E09 AC32–AC34：词法与多路召回融合。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `RetrievalFusionTests` | class | 16 | `class RetrievalFusionTests`  |
| `RetrievalFusionTests.test_ac32` | method | 17 | `def test_ac32(self) -> None` 候选含越权 Bank 和不适用时间 → 召回前过滤，输出前复核，不泄漏。 |
| `RetrievalFusionTests.test_ac33` | method | 68 | `def test_ac33(self) -> None` 关键反证排序低 → 反证独立通道；预算内未检查标 partial。 |
| `RetrievalFusionTests.test_ac34` | method | 112 | `def test_ac34(self) -> None` 无真实向量 provider 只有 hash → 轻量可用且标 hash；消融可复现。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.retrieval.fusion`
- `cognitive_memory.retrieval.fusion.ablation_report`
- `cognitive_memory.retrieval.fusion.fuse_channels`
- `cognitive_memory.retrieval.fusion.lexical_tokens`
- `cognitive_memory.retrieval.fusion.nfkc_normalize`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.retrieval.fusion](../../service/cognitive_memory/retrieval/fusion.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_retrieval_fusion.py`](../../../../service/tests/unit/test_retrieval_fusion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
