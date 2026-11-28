# cognitive_memory.tms

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tms/__init__.py`](../../../../../service/src/cognitive_memory/tms/__init__.py) · 12 行 · hash `2e7dc65f5ce0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tms/__init__.md` |
| 源码路径 | `service/src/cognitive_memory/tms/__init__.py` |
| 模块 | `cognitive_memory.tms` |
| 分类 | `service/tms` |
| 文档类型 | `service` |
| 行数 | 12 |

## 2. 职责

P4 Truth Maintenance System.

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.tms.engine`
- `cognitive_memory.tms.engine.TruthMaintenanceEngine`
- `cognitive_memory.tms.models`
- `cognitive_memory.tms.models.BeliefStatus`
- `cognitive_memory.tms.models.Justification`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.tms.engine](engine.md)
- [cognitive_memory.tms.models](models.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p4_schema_tombstone](../../../tests/unit/test_p4_schema_tombstone.md)
- [unit.test_p4_tms](../../../tests/unit/test_p4_tms.md)
- [unit.test_state_history_and_governance](../../../tests/unit/test_state_history_and_governance.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tms/__init__.py`](../../../../../service/src/cognitive_memory/tms/__init__.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
