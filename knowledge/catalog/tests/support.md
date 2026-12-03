# support

> 自动生成组件文档 · 源文件 [`service/tests/support.py`](../../../service/tests/support.py) · 15 行 · hash `1022e219df42`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/support.md` |
| 源码路径 | `service/tests/support.py` |
| 模块 | `support` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 15 |

## 2. 职责

Explicit synthetic evidence fixtures, stored in each test's scratch database.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `seed_evidence` | function | 5 | `def seed_evidence(db, reference, *, root=None, bank='personal')`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.evidence.object_store](../service/cognitive_memory/evidence/object_store.md)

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

直接打开 [`service/tests/support.py`](../../../service/tests/support.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
