# cognitive_memory.identity.grant_cache

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/identity/grant_cache.py`](../../../../../service/src/cognitive_memory/identity/grant_cache.py) · 60 行 · hash `495b0b058cd7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/identity/grant_cache.md` |
| 源码路径 | `service/src/cognitive_memory/identity/grant_cache.py` |
| 模块 | `cognitive_memory.identity.grant_cache` |
| 分类 | `service/identity` |
| 文档类型 | `service` |
| 行数 | 60 |

## 2. 职责

In-process grant snapshot cache. Revoke MUST invalidate immediately (P8).

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `GrantCache` | class | 11 | `class GrantCache` Thread-safe TTL cache keyed by agent_id → grant snapshot. Authenticate may read cache; revoke_grant / issue_grant must call invalidate. |
| `GrantCache.__init__` | method | 17 | `def __init__(self, *, ttl_sec: float=30.0) -> None`  |
| `GrantCache.get` | method | 22 | `def get(self, agent_id: str) -> dict[str, Any] \| None`  |
| `GrantCache.put` | method | 33 | `def put(self, agent_id: str, snapshot: dict[str, Any]) -> None`  |
| `GrantCache.invalidate` | method | 37 | `def invalidate(self, agent_id: str \| None=None) -> int` Drop one agent or entire cache. Returns number of entries removed. |
| `GrantCache.size` | method | 49 | `def size(self) -> int`  |
| `DEFAULT_GRANT_CACHE` | constant | 55 | `DEFAULT_GRANT_CACHE = GrantCache(ttl_sec=30.0)`  |
| `invalidate_grant_cache` | function | 58 | `def invalidate_grant_cache(agent_id: str \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `threading`
- `time`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.identity.grants](grants.md)
- [cognitive_memory.tms.tombstone](../tms/tombstone.md)
- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_p8_security_hardening](../../../tests/unit/test_p8_security_hardening.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/identity/grant_cache.py`](../../../../../service/src/cognitive_memory/identity/grant_cache.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
