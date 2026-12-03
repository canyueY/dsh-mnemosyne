# cognitive_memory.tms.tombstone

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tms/tombstone.py`](../../../../../service/src/cognitive_memory/tms/tombstone.py) · 272 行 · hash `66c8717ee3e8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tms/tombstone.md` |
| 源码路径 | `service/src/cognitive_memory/tms/tombstone.py` |
| 模块 | `cognitive_memory.tms.tombstone` |
| 分类 | `service/tms` |
| 文档类型 | `service` |
| 行数 | 272 |

## 2. 职责

P4 R17 / P8：Memory 失效 → Evidence → Claim → Knowledge → Strategy → TMS/cache 级联。

Claim 永不静默硬删；forget → tombstone。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 18 | `def _now() -> str`  |
| `_new_id` | function | 22 | `def _new_id(prefix: str='cle') -> str`  |
| `_json_list_contains` | function | 26 | `def _json_list_contains(raw: str \| None, needle: str) -> bool`  |
| `cascade_memory_invalidated` | function | 34 | `def cascade_memory_invalidated(db: Database, memory_id: str, *, hard: bool=False, actor: str='system') -> dict[str, Any]` Propagate delete/tombstone: Memory → Evidence → Claim → Knowledge → Strategy/Experience → TMS → grant cache note. Never invents replacements. Hard delete of mem… |

### `cascade_memory_invalidated`

Propagate delete/tombstone:

Memory → Evidence → Claim → Knowledge → Strategy/Experience → TMS → grant cache note.

Never invents replacements. Hard delete of memory does not hard-delete Claims —
Claims keep rows with lifecycle superseded, verification unverified.

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.identity.grant_cache`
- `cognitive_memory.identity.grant_cache.invalidate_grant_cache`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.tms.store`
- `cognitive_memory.tms.store.TmsStore`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.identity.grant_cache](../identity/grant_cache.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.tms.store](store.md)

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tms/tombstone.py`](../../../../../service/src/cognitive_memory/tms/tombstone.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
