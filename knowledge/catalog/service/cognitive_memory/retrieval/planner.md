# cognitive_memory.retrieval.planner

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/retrieval/planner.py`](../../../../../service/src/cognitive_memory/retrieval/planner.py) · 148 行 · hash `673ac746e7fa`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/retrieval/planner.md` |
| 源码路径 | `service/src/cognitive_memory/retrieval/planner.py` |
| 模块 | `cognitive_memory.retrieval.planner` |
| 分类 | `service/retrieval` |
| 文档类型 | `service` |
| 行数 | 148 |

## 2. 职责

RetrievalPlanner：规则优先决定是否检索及查询范围。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_HISTORY_RE` | constant | 11 | `_HISTORY_RE = re.compile('(上次\|上次我们\|之前\|从前\|那天\|那次\|记得\|记不记得\|有没有说过\|说过\|继续\|接着\|原定\|约定\|按照之前\|按我们说好\|讨论过\|聊过\|你还记得\|你记得\|历史\|回顾\|当时\|那会儿\|上个月\|去年\|第一次\|last\\s+time\|remember\|previously\|as\\s+we\\s+(s`  |
| `_MAINTAIN_RE` | constant | 19 | `_MAINTAIN_RE = re.compile('(改了\|变了\|不对\|记错\|不是这样\|纠正\|更正\|取消\|作废\|已经不\|以前说的.*错\|别再记\|忘掉\|forget\|correct\|changed\|no\\s+longer)', re.IGNORECASE)`  |
| `_DECISION_RE` | constant | 25 | `_DECISION_RE = re.compile('(按(照)?(之前\|原定\|约定)\|方案执行\|照着办\|别违背\|约束\|红线)', re.IGNORECASE)`  |
| `_CHITCHAT_RE` | constant | 30 | `_CHITCHAT_RE = re.compile('^(你好\|您好\|早\|晚安\|在吗\|在不在\|嗨\|哈喽\|hello\|hi\|hey\|嗯\|哦\|好的\|谢谢\|拜拜\|再见)[\\s！!。.~～?？]*$', re.IGNORECASE)`  |
| `QueryPlan` | class | 38 | `class QueryPlan`  |
| `QueryPlan.to_dict` | method | 50 | `def to_dict(self) -> dict[str, Any]`  |
| `plan_retrieval` | function | 54 | `def plan_retrieval(query: str, *, force: bool=False, default_mode: str='current', default_limit: int=8) -> QueryPlan`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `dataclasses`
- `dataclasses.asdict`
- `dataclasses.dataclass`
- `dataclasses.field`
- `re`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.retrieval](__init__.md)
- [cognitive_memory.retrieval.pipeline](pipeline.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/retrieval/planner.py`](../../../../../service/src/cognitive_memory/retrieval/planner.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
