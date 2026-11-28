# cognitive_memory.components.profiles

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/components/profiles.py`](../../../../../service/src/cognitive_memory/components/profiles.py) · 51 行 · hash `978af6e5d5b5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/components/profiles.md` |
| 源码路径 | `service/src/cognitive_memory/components/profiles.py` |
| 模块 | `cognitive_memory.components.profiles` |
| 分类 | `service/components` |
| 文档类型 | `service` |
| 行数 | 51 |

## 2. 职责

Composition Profiles — 模板起点，不锁定后续选择。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `list_profiles` | function | 44 | `def list_profiles() -> list[dict[str, Any]]`  |
| `get_profile` | function | 48 | `def get_profile(profile_id: str) -> dict[str, Any] \| None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.components](__init__.md)
- [cognitive_memory.node_cli](../node_cli.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_node_config](../../../tests/unit/test_node_config.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/components/profiles.py`](../../../../../service/src/cognitive_memory/components/profiles.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
