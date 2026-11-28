# unit.test_answer_selection

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_answer_selection.py`](../../../../service/tests/unit/test_answer_selection.py) · 179 行 · hash `491e71bc7e43`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_answer_selection.md` |
| 源码路径 | `service/tests/unit/test_answer_selection.py` |
| 模块 | `unit.test_answer_selection` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 179 |

## 2. 职责

E03 AC10–AC16：AnswerSelection 有限选择。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AnswerSelectionTests` | class | 16 | `class AnswerSelectionTests`  |
| `AnswerSelectionTests.setUp` | method | 17 | `def setUp(self) -> None`  |
| `AnswerSelectionTests.tearDown` | method | 26 | `def tearDown(self) -> None`  |
| `AnswerSelectionTests._set_validity` | method | 30 | `def _set_validity(self, claim_id: str, *, vf: str \| None, vt: str \| None) -> None`  |
| `AnswerSelectionTests._propose` | method | 37 | `def _propose(self, text: str) -> dict`  |
| `AnswerSelectionTests._set_scope` | method | 44 | `def _set_scope(self, claim_id: str, scope: dict) -> None`  |
| `AnswerSelectionTests.test_ac10` | method | 67 | `def test_ac10(self) -> None` A 到 t2 失效，B 从 t2 生效 → t1 选 A，t3 选 B。 |
| `AnswerSelectionTests.test_ac11` | method | 94 | `def test_ac11(self) -> None` 较旧事件晚入库 → 不按接收时间覆盖新状态。 |
| `AnswerSelectionTests.test_ac12` | method | 110 | `def test_ac12(self) -> None` A 否定与作者 B 观点不合并。 |
| `AnswerSelectionTests.test_ac13` | method | 125 | `def test_ac13(self) -> None` 仅晚上声明 → 问白天永久则未知。 |
| `AnswerSelectionTests.test_ac14` | method | 138 | `def test_ac14(self) -> None` 预算耗尽且反证未检查完 → unknown/partial + budget_exhausted。 |
| `AnswerSelectionTests.test_ac15` | method | 152 | `def test_ac15(self) -> None` 自述偏好可引用，但不写客观 verified。 |
| `AnswerSelectionTests.test_ac16` | method | 167 | `def test_ac16(self) -> None` 无法解析目标 → unsupported_query/needs_target。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.answer_selection`
- `cognitive_memory.cognition.answer_selection.AnswerSelectionService`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `json`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.answer_selection](../../service/cognitive_memory/cognition/answer_selection.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)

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

直接打开 [`service/tests/unit/test_answer_selection.py`](../../../../service/tests/unit/test_answer_selection.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
