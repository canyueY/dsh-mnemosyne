# legacy.dsh-plugin.service.src.mnemosyne.cognition.promote

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.py) · 29 行 · hash `c52491bc3904`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.md` |
| 源码路径 | `legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.py` |
| 模块 | `legacy.dsh-plugin.service.src.mnemosyne.cognition.promote` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 29 |

## 2. 职责

慢速通道：候选晋升规则（V1：多证据 / 用户明确陈述可激活）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `maybe_promote` | function | 10 | `def maybe_promote(service: MemoryService, memory_id: str) -> bool`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `mnemosyne.core.service`
- `mnemosyne.core.service.MemoryService`
- `mnemosyne.domain.models`
- `mnemosyne.domain.models.MemoryStatus`
- `mnemosyne.domain.models.MemoryType`
- `mnemosyne.domain.models.MemoryUpdateIn`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/cognitive/fixtures/golden_samples.json](../../../../../../../tests/cognitive/fixtures/golden_samples.md)
- [cognitive.test_golden_samples](../../../../../../../tests/cognitive/test_golden_samples.md)
- [contract.test_emotion_feedback_bank_e2e](../../../../../../../tests/contract/test_emotion_feedback_bank_e2e.md)
- [unit.test_attributed_feedback_learning](../../../../../../../tests/unit/test_attributed_feedback_learning.md)
- [unit.test_experience_loop](../../../../../../../tests/unit/test_experience_loop.md)
- [unit.test_feedback_promote_loop](../../../../../../../tests/unit/test_feedback_promote_loop.md)
- [unit.test_shallow_memory](../../../../../../../tests/unit/test_shallow_memory.md)
- [unit.test_theory_loops](../../../../../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.py`](../../../../../../../../../legacy/dsh-plugin/service/src/mnemosyne/cognition/promote.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
