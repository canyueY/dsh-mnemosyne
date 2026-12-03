# contract.test_staged_content_import

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_staged_content_import.py`](../../../../service/tests/contract/test_staged_content_import.py) · 94 行 · hash `43761f3b3096`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_staged_content_import.md` |
| 源码路径 | `service/tests/contract/test_staged_content_import.py` |
| 模块 | `contract.test_staged_content_import` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 94 |

## 2. 职责

E14 AC47 / AC50：分阶段导入重放与内容重导入。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `BOOK_V1` | constant | 12 | `BOOK_V1 = '第一章\n\n旧段落 alpha。\n'`  |
| `BOOK_V2` | constant | 17 | `BOOK_V2 = '第一章\n\n新段落 beta。\n'`  |
| `StagedContentImportTests` | class | 23 | `class StagedContentImportTests`  |
| `StagedContentImportTests.setUp` | method | 24 | `def setUp(self) -> None`  |
| `StagedContentImportTests.tearDown` | method | 29 | `def tearDown(self) -> None`  |
| `StagedContentImportTests.test_ac47` | method | 33 | `def test_ac47(self) -> None` staging 导入中断 → 恢复幂等，对账明确，无双正式注入。 |
| `StagedContentImportTests.test_ac50` | method | 60 | `def test_ac50(self) -> None` 书段 rev1→rev2：走 E02 失效，权限/tombstone 不被绕过。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.migration.text_book_import`
- `cognitive_memory.migration.text_book_import.TextBookImportPipeline`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.migration.text_book_import](../../service/cognitive_memory/migration/text_book_import.md)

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

直接打开 [`service/tests/contract/test_staged_content_import.py`](../../../../service/tests/contract/test_staged_content_import.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
