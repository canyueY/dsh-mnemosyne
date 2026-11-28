# unit.test_mem0_inspired_bank_search

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_mem0_inspired_bank_search.py`](../../../../service/tests/unit/test_mem0_inspired_bank_search.py) · 67 行 · hash `2d39c90a5630`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_mem0_inspired_bank_search.md` |
| 源码路径 | `service/tests/unit/test_mem0_inspired_bank_search.py` |
| 模块 | `unit.test_mem0_inspired_bank_search` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 67 |

## 2. 职责

Real SQLite/API/MCP regression for scoped recall and expiry starvation.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ScopedBankSearchTests` | class | 11 | `class ScopedBankSearchTests`  |
| `ScopedBankSearchTests.setUp` | method | 12 | `def setUp(self)`  |
| `ScopedBankSearchTests.tearDown` | method | 17 | `def tearDown(self)`  |
| `ScopedBankSearchTests.add` | method | 20 | `def add(self, content='coffee', **kw)`  |
| `ScopedBankSearchTests.test_scopes_before_limit_in_all_recall_branches` | method | 23 | `def test_scopes_before_limit_in_all_recall_branches(self)`  |
| `ScopedBankSearchTests.test_expired_records_cannot_starve_live_result` | method | 35 | `def test_expired_records_cannot_starve_live_result(self)`  |
| `ScopedBankSearchTests.test_scope_is_not_sql_or_fts_syntax` | method | 43 | `def test_scope_is_not_sql_or_fts_syntax(self)`  |
| `ScopedBankSearchTests.test_bm25_prefers_focused_match_over_newer_long_record` | method | 47 | `def test_bm25_prefers_focused_match_over_newer_long_record(self)`  |
| `ScopedBankSearchTests.test_bad_expiry_fails_closed_but_history_is_preserved` | method | 52 | `def test_bad_expiry_fails_closed_but_history_is_preserved(self)`  |
| `ScopedBankSearchTests.test_api_and_mcp_preserve_scopes` | method | 57 | `def test_api_and_mcp_preserve_scopes(self)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.mcp.server`
- `cognitive_memory.mcp.server._dispatch`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.mcp.server](../../service/cognitive_memory/mcp/server.md)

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

直接打开 [`service/tests/unit/test_mem0_inspired_bank_search.py`](../../../../service/tests/unit/test_mem0_inspired_bank_search.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
