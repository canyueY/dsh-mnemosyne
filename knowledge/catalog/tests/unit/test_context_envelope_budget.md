# unit.test_context_envelope_budget

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_context_envelope_budget.py`](../../../../service/tests/unit/test_context_envelope_budget.py) · 145 行 · hash `5657006f2903`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_context_envelope_budget.md` |
| 源码路径 | `service/tests/unit/test_context_envelope_budget.py` |
| 模块 | `unit.test_context_envelope_budget` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 145 |

## 2. 职责

E04 AC17–AC19：完整上下文预算信封。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ContextEnvelopeBudgetTests` | class | 17 | `class ContextEnvelopeBudgetTests`  |
| `ContextEnvelopeBudgetTests.test_ac17` | method | 18 | `def test_ac17(self) -> None` 全部固定分区计入，先预留再裁剪记忆。 |
| `ContextEnvelopeBudgetTests.test_ac18` | method | 57 | `def test_ac18(self) -> None` 固定开销已超限 → 不适配，fits 不为 true。 |
| `ContextEnvelopeBudgetTests.test_ac19` | method | 113 | `def test_ac19(self) -> None` 无准确 tokenizer → estimated，不宣称精确硬上限。 |
| `ContextEnvelopeBudgetTests.test_estimate_fn_basic` | method | 138 | `def test_estimate_fn_basic(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.ContextBuildIn`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.retrieval.context_budget`
- `cognitive_memory.retrieval.context_budget.build_context_envelope`
- `cognitive_memory.retrieval.context_budget.estimate_tokens_chars`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.retrieval.context_budget](../../service/cognitive_memory/retrieval/context_budget.md)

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

直接打开 [`service/tests/unit/test_context_envelope_budget.py`](../../../../service/tests/unit/test_context_envelope_budget.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
