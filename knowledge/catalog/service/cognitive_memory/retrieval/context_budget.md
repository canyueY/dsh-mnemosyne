# cognitive_memory.retrieval.context_budget

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/context_budget.py`](../../../../../service/src/cognitive_memory/retrieval/context_budget.py) · 213 行 · hash `bc6e7736746d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/context_budget.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/context_budget.py` |
| 模块 | `cognitive_memory.retrieval.context_budget` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 213 |

## 2. 职责

Context envelope budget（E04）。

分区：stable_prefix / tools / history / header_tags / memory / output_reserve。
无精确 tokenizer 时 measurement=estimated|unknown，不宣称真实精确 token 上限。
先预留固定开销与输出，再裁剪记忆；固定开销已超限 → fits=false。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `estimate_tokens_chars` | function | 17 | `def estimate_tokens_chars(text: str) -> int` 保守字符启发式：约 2 字符 ≈ 1 token；空串计 0。 |
| `DEFAULT_SECTION_ORDER` | constant | 25 | `DEFAULT_SECTION_ORDER = ('stable_prefix', 'tools', 'history', 'header_tags', 'memory', 'output_reserve')`  |
| `normalize_budget_config` | function | 35 | `def normalize_budget_config(raw: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `build_context_envelope` | function | 50 | `def build_context_envelope(*, token_budget: int, sections: dict[str, Any], memory_candidates: list[dict[str, Any]] \| None=None, estimate_fn: EstimateFn \| None=None, measurement: str \| None=None, has_accurate_tokenizer: bool=False, config: dict[str, Any] \| None=None, preserve_tags: bool=True) -> dict[str, Any]` 构建预算信封。 sections 值可为 str 或 {"text":..., "tokens": int}。 memory_candidates: [{id, content, tags?, ...}]，按序尝试装入。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`
- `typing.Callable`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/context_budget.py`](../../../../../service/src/cognitive_memory/retrieval/context_budget.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
