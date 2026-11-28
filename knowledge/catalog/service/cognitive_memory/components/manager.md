# cognitive_memory.components.manager

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/components/manager.py`](../../../../../service/src/cognitive_memory/components/manager.py) · 480 行 · hash `d69774c3bc18`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/components/manager.md` |
| 源码路径 | `service/src/cognitive_memory/components/manager.py` |
| 模块 | `cognitive_memory.components.manager` |
| 分类 | `service/components` |
| 文档类型 | `service` |
| 行数 | 480 |

## 2. 职责

Component Manager v0 — 本地源安装/启用/健康/禁用/回滚。

安装成功 ≠ 已授权（ENGINEERING_CONSTRAINTS）。
不做社区市场；Git 仅支持「已检出目录」作为本地路径。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `STATES` | constant | 26 | `STATES = ('discovered', 'installed', 'configured', 'enabled', 'disabled', 'failed', 'removed')`  |
| `_now` | function | 37 | `def _now() -> str`  |
| `components_root` | function | 41 | `def components_root(data_dir: Path \| str) -> Path`  |
| `ComponentRecord` | class | 49 | `class ComponentRecord`  |
| `ComponentRecord.to_dict` | method | 63 | `def to_dict(self) -> dict[str, Any]`  |
| `ComponentRecord.from_dict` | method | 80 | `def from_dict(cls, data: dict[str, Any]) -> 'ComponentRecord'`  |
| `ComponentManager` | class | 97 | `class ComponentManager`  |
| `ComponentManager.__init__` | method | 98 | `def __init__(self, data_dir: Path \| str, *, registry: ComponentRegistry \| None=None, builtin_provides: list[str] \| None=None) -> None`  |
| `ComponentManager._load` | method | 121 | `def _load(self) -> None`  |
| `ComponentManager._save` | method | 137 | `def _save(self) -> None`  |
| `ComponentManager.list` | method | 146 | `def list(self) -> list[dict[str, Any]]`  |
| `ComponentManager.get` | method | 149 | `def get(self, component_id: str) -> dict[str, Any] \| None`  |
| `ComponentManager.inspect` | method | 153 | `def inspect(self, source: Path \| str) -> dict[str, Any]`  |
| `ComponentManager._installed_manifests` | method | 165 | `def _installed_manifests(self) -> list[FullComponentManifest]`  |
| `ComponentManager.resolve` | method | 184 | `def resolve(self, source: Path \| str) -> dict[str, Any]`  |
| `ComponentManager.install` | method | 196 | `def install(self, source: Path \| str, *, force: bool=False, skip_resolve: bool=False, authorize: bool=False) -> dict[str, Any]`  |
| `ComponentManager.configure` | method | 300 | `def configure(self, component_id: str, config: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `ComponentManager.enable` | method | 311 | `def enable(self, component_id: str, *, require_auth: bool=False) -> dict[str, Any]`  |
| `ComponentManager.disable` | method | 328 | `def disable(self, component_id: str) -> dict[str, Any]`  |
| `ComponentManager.authorize` | method | 337 | `def authorize(self, component_id: str) -> dict[str, Any]`  |
| `ComponentManager.health` | method | 367 | `def health(self, component_id: str) -> dict[str, Any]`  |
| `ComponentManager._domain_pack_paths` | method | 409 | `def _domain_pack_paths(self, install_dir: Path, manifest: FullComponentManifest) -> list[Path]`  |
| `ComponentManager._queue_or_note_domain_packs` | method | 426 | `def _queue_or_note_domain_packs(self, install_dir: Path, manifest: FullComponentManifest) -> dict[str, Any]` Install-time: queue domain packs for MemoryService registration (ontology only). |
| `ComponentManager.apply_pending_domain_packs` | method | 449 | `def apply_pending_domain_packs(self, service: Any) -> list[dict[str, Any]]`  |
| `ComponentManager.remove` | method | 454 | `def remove(self, component_id: str, *, purge: bool=True) -> dict[str, Any]`  |
| `ComponentManager.rollback_failed_install` | method | 467 | `def rollback_failed_install(self, component_id: str) -> dict[str, Any]` 失败态清理：删目录并标 removed。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.components.contract`
- `cognitive_memory.components.contract.ComponentRegistry`
- `cognitive_memory.components.manifest`
- `cognitive_memory.components.manifest.FullComponentManifest`
- `cognitive_memory.components.manifest.ManifestError`
- `cognitive_memory.components.manifest.find_manifest_file`
- `cognitive_memory.components.manifest.load_manifest`
- `cognitive_memory.components.manifest.parse_manifest`
- `cognitive_memory.components.resolver`
- `cognitive_memory.components.resolver.resolve_dependencies`
- `cognitive_memory.domains.registrar`
- `cognitive_memory.domains.registrar.drain_pending_domain_packs`
- `cognitive_memory.domains.registrar.queue_pending_domain_pack`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `pathlib`
- `pathlib.Path`
- `shutil`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.components.contract](contract.md)
- [cognitive_memory.components.manifest](manifest.md)
- [cognitive_memory.components.resolver](resolver.md)
- [cognitive_memory.domains.registrar](../domains/registrar.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.components](__init__.md)
- [cognitive_memory.node_cli](../node_cli.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_adoption_manager](../../../tests/unit/test_adoption_manager.md)
- [unit.test_component_manager](../../../tests/unit/test_component_manager.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/components/manager.py`](../../../../../service/src/cognitive_memory/components/manager.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
