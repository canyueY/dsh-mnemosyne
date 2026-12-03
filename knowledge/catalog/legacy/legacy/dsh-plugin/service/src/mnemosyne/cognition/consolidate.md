# legacy.dsh-plugin.service.src.mnemosyne.cognition.consolidate

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.py) · 61 行 · hash `fb175154eb9b`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.cognition.consolidate` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 61 |

## 2. 职责

慢速通道：观察 → 情节候选（V1 规则版，可替换为 LLM）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `consolidate_observation` | function | 13 | `def consolidate_observation(service: MemoryService, observation_id: str) -> str \| None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `json`
- `mnemosyne.core.service`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.MemoryProposeIn`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryType`
- `mnemosyne.domain.models.SourceKind`
- `sqlite3`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_retrieval_quality_ma](../../../../../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_session_consolidation](../../../../../../../tests/unit/test_session_consolidation.md)
- [unit.test_shallow_memory](../../../../../../../tests/unit/test_shallow_memory.md)
- [unit.test_source_coverage_contract](../../../../../../../tests/unit/test_source_coverage_contract.md)
- [unit.test_worker_fencing](../../../../../../../tests/unit/test_worker_fencing.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/cognition/consolidate.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
