# cognitive_memory.components.resolver

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/components/resolver.py`](../../../../../service/src/cognitive_memory/components/resolver.py) · 62 行 · hash `b02cd4362eac`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/components/resolver.md` |
| 源码路径 | `service/src/cognitive_memory/components/resolver.py` |
| 模块 | `cognitive_memory.components.resolver` |
| 分类 | `service/components` |
| 文档类型 | `service` |
| 行数 | 62 |

## 2. 职责

Dependency resolver for Component Manifest interfaces.requires.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ResolveResult` | class | 13 | `class ResolveResult`  |
| `ResolveResult.to_dict` | method | 19 | `def to_dict(self) -> dict[str, Any]`  |
| `collect_provides` | function | 28 | `def collect_provides(manifests: Iterable[FullComponentManifest]) -> dict[str, str]` iface -> component_id (first wins). |
| `resolve_dependencies` | function | 37 | `def resolve_dependencies(target: FullComponentManifest, *, installed: Iterable[FullComponentManifest] \| None=None, builtin_provides: Iterable[str] \| None=None) -> ResolveResult`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.components.manifest`
- `cognitive_memory.components.manifest.FullComponentManifest`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `typing`
- `typing.Any`
- `typing.Iterable`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.components.manifest](manifest.md)

## 5. 被谁使用

- [cognitive_memory.components](__init__.md)
- [cognitive_memory.components.manager](manager.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/components/resolver.py`](../../../../../service/src/cognitive_memory/components/resolver.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
