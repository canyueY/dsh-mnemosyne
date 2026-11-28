# cognitive_memory.fault.inject

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/fault/inject.py`](../../../../../service/src/cognitive_memory/fault/inject.py) · 129 行 · hash `1159d15628ee`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/fault/inject.md` |
| 源码路径 | `service/src/cognitive_memory/fault/inject.py` |
| 模块 | `cognitive_memory.fault.inject` |
| 分类 | `service/fault` |
| 文档类型 | `service` |
| 行数 | 129 |

## 2. 职责

Controlled fault injection for P7 repair validation (test / drill only).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `inject_redirect_without_tombstone` | function | 11 | `def inject_redirect_without_tombstone(db: Database, *, claim_id: str, redirects_to: str) -> dict[str, Any]` Set redirects_to while leaving lifecycle as proposed (invariant break). |
| `inject_verified_without_evidence` | function | 28 | `def inject_verified_without_evidence(db: Database, *, claim_id: str) -> dict[str, Any]` Force lifecycle=verified with zero claim_evidence links. |
| `inject_silent_verified_on_proposed` | function | 57 | `def inject_silent_verified_on_proposed(db: Database, *, claim_id: str) -> dict[str, Any]` Keep lifecycle=proposed but set verification_status=verified (silent Verified). |
| `inject_verified_status_lifecycle_mismatch` | function | 89 | `def inject_verified_status_lifecycle_mismatch(db: Database, *, claim_id: str) -> dict[str, Any]` verification_status=verified while lifecycle stays supported (mismatch). |
| `INJECTORS` | constant | 123 | `INJECTORS = {'redirect_without_tombstone': inject_redirect_without_tombstone, 'verified_without_evidence': inject_verified_without_evidence, 'silent_verified_on_proposed': `  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.storage.db](../storage/db.md)

## 5. 被谁使用

- [cognitive_memory.fault.validation](validation.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_staged_content_import](../../../tests/contract/test_staged_content_import.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [unit.test_p7_fault_pipeline](../../../tests/unit/test_p7_fault_pipeline.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/fault/inject.py`](../../../../../service/src/cognitive_memory/fault/inject.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
