# unit.test_text_book_anchors

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_text_book_anchors.py`](../../../../service/tests/unit/test_text_book_anchors.py) · 55 行 · hash `3c7cb6ed1acb`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_text_book_anchors.md` |
| 源码路径 | `service/tests/unit/test_text_book_anchors.py` |
| 模块 | `unit.test_text_book_anchors` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 55 |

## 2. 职责

E14 AC48–AC49：书籍定位与作者观点。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SAMPLE` | constant | 14 | `SAMPLE = '第一章 开端\n\n这是第一段观点：世界是平的。\n\n这是第二段。\n\n第二章 发展\n\n作者认为：时间是循环的。\n'`  |
| `TextBookAnchorTests` | class | 26 | `class TextBookAnchorTests`  |
| `TextBookAnchorTests.test_ac48` | method | 27 | `def test_ac48(self) -> None` UTF-8 章段无可靠页码 → 章段/hash/revision 可定位，page=null。 |
| `TextBookAnchorTests.test_ac49` | method | 42 | `def test_ac49(self) -> None` 作者未核验观点 → 保留 author_claim，不自动成自我信念或 verified。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domains.text_book`
- `cognitive_memory.domains.text_book.author_claim_from_paragraph`
- `cognitive_memory.domains.text_book.parse_text_book`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domains.text_book](../../service/cognitive_memory/domains/text_book.md)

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

直接打开 [`service/tests/unit/test_text_book_anchors.py`](../../../../service/tests/unit/test_text_book_anchors.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
