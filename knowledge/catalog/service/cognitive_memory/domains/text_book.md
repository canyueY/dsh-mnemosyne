# cognitive_memory.domains.text_book

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domains/text_book.py`](../../../../../service/src/cognitive_memory/domains/text_book.py) · 121 行 · hash `36f9a64ee7e5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domains/text_book.md` |
| 源码路径 | `service/src/cognitive_memory/domains/text_book.py` |
| 模块 | `cognitive_memory.domains.text_book` |
| 分类 | `service/domains` |
| 文档类型 | `service` |
| 行数 | 121 |

## 2. 职责

UTF-8 书籍/长文 TXT 首域（E14）。

chapter / paragraph / revision / hash 定位；未知页码 page=null。
作者观点保留为 author_claim，不自动成自我信念或 verified。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_CHAPTER_RE` | constant | 15 | `_CHAPTER_RE = re.compile('^(?:第[一二三四五六七八九十百千0-9]+章\|Chapter\\s+\\d+\|CHAPTER\\s+\\d+)[^\\n]*$', re.MULTILINE \| re.IGNORECASE)`  |
| `content_hash` | function | 21 | `def content_hash(text: str) -> str`  |
| `parse_text_book` | function | 26 | `def parse_text_book(text: str, *, book_id: str, revision: str='rev1', title: str='') -> dict[str, Any]`  |
| `author_claim_from_paragraph` | function | 99 | `def author_claim_from_paragraph(para: dict[str, Any], *, author: str='author') -> dict[str, Any]` 作者未核验观点 → author_claim，非自我信念、非 verified。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `hashlib`
- `re`
- `typing`
- `typing.Any`
- `unicodedata`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.migration.text_book_import](../migration/text_book_import.md)
- [unit.test_text_book_anchors](../../../tests/unit/test_text_book_anchors.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [unit.test_text_book_anchors](../../../tests/unit/test_text_book_anchors.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domains/text_book.py`](../../../../../service/src/cognitive_memory/domains/text_book.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
