# cognitive_memory.components.manifest

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/components/manifest.py`](../../../../../service/src/cognitive_memory/components/manifest.py) · 167 行 · hash `0ad061c50de4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/components/manifest.md` |
| 源码路径 | `service/src/cognitive_memory/components/manifest.py` |
| 模块 | `cognitive_memory.components.manifest` |
| 分类 | `service/components` |
| 文档类型 | `service` |
| 行数 | 167 |

## 2. 职责

Component Manifest v0 — 对齐 docs/MNEMOSYNE_COMPONENT_SPEC.md。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MANIFEST_FILENAMES` | constant | 13 | `MANIFEST_FILENAMES = ('mnemosyne.component.json', 'component.json', 'manifest.json')`  |
| `VALID_TYPES` | constant | 19 | `VALID_TYPES = frozenset({'provider', 'adapter', 'extension', 'consumer'})`  |
| `ManifestError` | class | 22 | `class ManifestError`  |
| `ManifestError.__init__` | method | 23 | `def __init__(self, message: str, *, code: str='invalid_manifest')`  |
| `FullComponentManifest` | class | 29 | `class FullComponentManifest`  |
| `FullComponentManifest.to_dict` | method | 46 | `def to_dict(self) -> dict[str, Any]`  |
| `FullComponentManifest.to_contract_manifest` | method | 66 | `def to_contract_manifest(self) -> ComponentManifest`  |
| `parse_manifest` | function | 86 | `def parse_manifest(data: dict[str, Any]) -> FullComponentManifest`  |
| `load_manifest` | function | 142 | `def load_manifest(path: Path \| str) -> FullComponentManifest`  |
| `find_manifest_file` | function | 161 | `def find_manifest_file(root: Path) -> Path \| None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.components.contract`
- `cognitive_memory.components.contract.ComponentManifest`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `json`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.components.contract](contract.md)

## 5. 被谁使用

- [cognitive_memory.components](__init__.md)
- [cognitive_memory.components.manager](manager.md)
- [cognitive_memory.components.resolver](resolver.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_session_recovery_e2e](../../../tests/contract/test_session_recovery_e2e.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_session_checkpoint](../../../tests/unit/test_session_checkpoint.md)
- [unit.test_upgrade_compatibility](../../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/components/manifest.py`](../../../../../service/src/cognitive_memory/components/manifest.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
