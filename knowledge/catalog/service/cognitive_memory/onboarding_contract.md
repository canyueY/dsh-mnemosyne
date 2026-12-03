# cognitive_memory.onboarding_contract

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/onboarding_contract.py`](../../../../service/src/cognitive_memory/onboarding_contract.py) · 23 行 · hash `f62809cfdfd0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/onboarding_contract.md` |
| 源码路径 | `service/src/cognitive_memory/onboarding_contract.py` |
| 模块 | `cognitive_memory.onboarding_contract` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 23 |

## 2. 职责

Machine-readable bootstrap contract; loaded only when schema tooling needs it.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `BootstrapManifest` | class | 6 | `class BootstrapManifest`  |

## 4. 导入与依赖

原始导入：

- `pydantic`
- `pydantic.BaseModel`
- `pydantic.ConfigDict`
- `typing`
- `typing.Any`
- `typing.Literal`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [export_bootstrap_manifest](../../service-scripts/export_bootstrap_manifest.md)
- [cognitive_memory.onboarding](onboarding.md)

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

直接打开 [`service/src/cognitive_memory/onboarding_contract.py`](../../../../service/src/cognitive_memory/onboarding_contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
