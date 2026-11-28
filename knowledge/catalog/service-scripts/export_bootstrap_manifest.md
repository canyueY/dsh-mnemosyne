# export_bootstrap_manifest

> 自动生成组件文档 · 源文件 [`service/scripts/export_bootstrap_manifest.py`](../../../service/scripts/export_bootstrap_manifest.py) · 17 行 · hash `fea8cd91e0ed`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/export_bootstrap_manifest.md` |
| 源码路径 | `service/scripts/export_bootstrap_manifest.py` |
| 模块 | `export_bootstrap_manifest` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 17 |

## 2. 职责

Regenerate distributable manifest/schema after changing the runtime source.

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

原始导入：

- `cognitive_memory.onboarding`
- `cognitive_memory.onboarding.manifest`
- `cognitive_memory.onboarding_contract`
- `cognitive_memory.onboarding_contract.BootstrapManifest`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.onboarding](../service/cognitive_memory/onboarding.md)
- [cognitive_memory.onboarding_contract](../service/cognitive_memory/onboarding_contract.md)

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

直接打开 [`service/scripts/export_bootstrap_manifest.py`](../../../service/scripts/export_bootstrap_manifest.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
