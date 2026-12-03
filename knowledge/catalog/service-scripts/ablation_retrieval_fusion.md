# ablation_retrieval_fusion

> 自动生成组件文档 · 源文件 [`service/scripts/ablation_retrieval_fusion.py`](../../../service/scripts/ablation_retrieval_fusion.py) · 42 行 · hash `95cfe78a4c9c`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/ablation_retrieval_fusion.md` |
| 源码路径 | `service/scripts/ablation_retrieval_fusion.py` |
| 模块 | `ablation_retrieval_fusion` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 42 |

## 2. 职责

E09 消融：基线 / 词法 / 融合（离线 hash，无付费模型）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 11 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `main` | function | 17 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.retrieval.fusion`
- `cognitive_memory.retrieval.fusion.ablation_report`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.retrieval.fusion](../service/cognitive_memory/retrieval/fusion.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/ablation_retrieval_fusion.py`](../../../service/scripts/ablation_retrieval_fusion.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
