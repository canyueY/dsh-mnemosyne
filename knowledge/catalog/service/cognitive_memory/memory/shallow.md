# cognitive_memory.memory.shallow

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/memory/shallow.py`](../../../../../service/src/cognitive_memory/memory/shallow.py) · 140 行 · hash `9777a4b71049`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/memory/shallow.md` |
| 源码路径 | `service/src/cognitive_memory/memory/shallow.py` |
| 模块 | `cognitive_memory.memory.shallow` |
| 分类 | `service/memory` |
| 文档类型 | `service` |
| 行数 | 140 |

## 2. 职责

External perception: provisional candidates, periodic extraction, selection.

Age is measured from capture (not an untrusted upstream event clock). Original
observations remain evidence; extracted words are lossy, unverified retrieval cues.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `policy` | function | 18 | `def policy()`  |
| `clock` | function | 27 | `def clock(value=None)`  |
| `stage_at` | function | 36 | `def stage_at(created, now=None, p=None)`  |
| `extract` | function | 42 | `def extract(text, limit)`  |
| `is_external_perception` | function | 49 | `def is_external_perception(kind, metadata, p=None)`  |
| `create_shallow` | function | 61 | `def create_shallow(service, conn, obs, now)`  |
| `maintain` | function | 88 | `def maintain(service, now=None, limit=100)`  |
| `select` | function | 119 | `def select(service, memory_id, *, reason, actor)` Record explicit review, then use the existing evidence promotion gate. |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.cognition.promote`
- `cognitive_memory.cognition.promote.maybe_promote`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.Memory`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.governance.policy`
- `cognitive_memory.governance.policy.assert_allow_store`
- `cognitive_memory.memory.banks`
- `cognitive_memory.memory.banks.normalize_bank_id`
- `cognitive_memory.storage.ids`
- `cognitive_memory.storage.ids.new_id`
- `collections`
- `collections.Counter`
- `datetime`
- `datetime.datetime`
- `datetime.timedelta`
- `datetime.timezone`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `re`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.governance.policy](../governance/policy.md)
- [cognitive_memory.memory.banks](banks.md)
- [cognitive_memory.storage.ids](../storage/ids.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.cognition.consolidate](../cognition/consolidate.md)
- [cognitive_memory.cognition.promote](../cognition/promote.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.jobs.dispatcher](../jobs/dispatcher.md)
- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_shallow_memory](../../../tests/unit/test_shallow_memory.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/memory/shallow.py`](../../../../../service/src/cognitive_memory/memory/shallow.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
