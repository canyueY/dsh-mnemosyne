# legacy/dsh-plugin/package.json

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/package.json`](../../../../../legacy/dsh-plugin/package.json) · 65 行 · hash `0f7aa179d62c`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/package.md` |
| 源码路径 | `legacy/dsh-plugin/package.json` |
| 模块 | `-` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 65 |

## 2. 职责

package.json configuration

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

_无显式导入。_

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `author`
- `bugs`
- `description`
- `dsh`
- `engines`
- `exports`
- `files`
- `homepage`
- `keywords`
- `license`
- `main`
- `name`
- `peerDependencies`
- `peerDependenciesMeta`
- `repository`
- `scripts`
- `type`
- `version`


## 7. 关联测试

- [contract.test_storage_provider_boundary](../../../tests/contract/test_storage_provider_boundary.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/package.json`](../../../../../legacy/dsh-plugin/package.json)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
