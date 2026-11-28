# unit.test_component_manager

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_component_manager.py`](../../../../service/tests/unit/test_component_manager.py) · 137 行 · hash `e673461ea68d`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_component_manager.md` |
| 源码路径 | `service/tests/unit/test_component_manager.py` |
| 模块 | `unit.test_component_manager` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 137 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_write_component` | function | 16 | `def _write_component(root: Path, *, cid: str, requires: list[str] \| None=None) -> Path`  |
| `ComponentManagerTests` | class | 41 | `class ComponentManagerTests`  |
| `ComponentManagerTests.setUp` | method | 42 | `def setUp(self) -> None`  |
| `ComponentManagerTests.tearDown` | method | 48 | `def tearDown(self) -> None`  |
| `ComponentManagerTests.test_parse_keeps_unknown_extensions` | method | 51 | `def test_parse_keeps_unknown_extensions(self) -> None`  |
| `ComponentManagerTests.test_install_does_not_authorize` | method | 58 | `def test_install_does_not_authorize(self) -> None`  |
| `ComponentManagerTests.test_lifecycle_enable_health_disable_remove` | method | 67 | `def test_lifecycle_enable_health_disable_remove(self) -> None`  |
| `ComponentManagerTests.test_resolve_missing_requires` | method | 83 | `def test_resolve_missing_requires(self) -> None`  |
| `ComponentManagerTests.test_resolve_with_peer` | method | 93 | `def test_resolve_with_peer(self) -> None`  |
| `ComponentManagerTests.test_failed_install_invalid_manifest` | method | 105 | `def test_failed_install_invalid_manifest(self) -> None`  |
| `ComponentManagerTests.test_profiles` | method | 116 | `def test_profiles(self) -> None`  |
| `ComponentManagerTests.test_builtin_provides_satisfy` | method | 122 | `def test_builtin_provides_satisfy(self) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.components.contract`
- `cognitive_memory.components.contract.UnauthorizedComponentError`
- `cognitive_memory.components.manager`
- `cognitive_memory.components.manager.ComponentManager`
- `cognitive_memory.components.manifest`
- `cognitive_memory.components.manifest.load_manifest`
- `cognitive_memory.components.manifest.parse_manifest`
- `cognitive_memory.components.profiles`
- `cognitive_memory.components.profiles.get_profile`
- `cognitive_memory.components.profiles.list_profiles`
- `cognitive_memory.components.resolver`
- `cognitive_memory.components.resolver.resolve_dependencies`
- `json`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.components.contract](../../service/cognitive_memory/components/contract.md)
- [cognitive_memory.components.manager](../../service/cognitive_memory/components/manager.md)
- [cognitive_memory.components.manifest](../../service/cognitive_memory/components/manifest.md)
- [cognitive_memory.components.profiles](../../service/cognitive_memory/components/profiles.md)
- [cognitive_memory.components.resolver](../../service/cognitive_memory/components/resolver.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/unit/test_component_manager.py`](../../../../service/tests/unit/test_component_manager.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
