# cognitive_memory.node_cli

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/node_cli.py`](../../../../service/src/cognitive_memory/node_cli.py) · 812 行 · hash `9bc12a3825e4`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/node_cli.md` |
| 源码路径 | `service/src/cognitive_memory/node_cli.py` |
| 模块 | `cognitive_memory.node_cli` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 812 |

## 2. 职责

Mnemosyne Node 管理入口（不依赖 DSH / 桌宠）。

用法：
  mnemosyne doctor|status|health|start|stop
  mnemosyne config show|init|validate
  mnemosyne backup|restore
  mnemosyne component list|inspect|install|enable|disable|health|authorize|remove|profiles
  mnemosyne authority show|transition|cutover-preview|cutover
  mnemosyne adopt export
  mnemosyne memory-bank status|init|migrate-legacy

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_ensure_src_path` | function | 27 | `def _ensure_src_path() -> None`  |
| `_paths` | function | 34 | `def _paths(data_dir: str) -> dict[str, Path]`  |
| `_load_cfg` | function | 41 | `def _load_cfg(args: argparse.Namespace)`  |
| `_effective_data_dir` | function | 49 | `def _effective_data_dir(args: argparse.Namespace) -> str`  |
| `_read_json` | function | 57 | `def _read_json(path: Path) -> dict[str, Any] \| None`  |
| `_pid_alive` | function | 66 | `def _pid_alive(pid: int) -> bool`  |
| `cmd_doctor` | function | 86 | `def cmd_doctor(args: argparse.Namespace) -> int`  |
| `cmd_memory_bank` | function | 196 | `def cmd_memory_bank(args: argparse.Namespace) -> int` Memory Bank 状态 / 从旧 DSH 路径迁出。 |
| `cmd_status` | function | 243 | `def cmd_status(args: argparse.Namespace) -> int`  |
| `cmd_health` | function | 263 | `def cmd_health(args: argparse.Namespace) -> int`  |
| `cmd_config` | function | 271 | `def cmd_config(args: argparse.Namespace) -> int`  |
| `cmd_backup` | function | 303 | `def cmd_backup(args: argparse.Namespace) -> int`  |
| `cmd_restore` | function | 311 | `def cmd_restore(args: argparse.Namespace) -> int`  |
| `cmd_start` | function | 324 | `def cmd_start(args: argparse.Namespace) -> int` 前台启动，或 --background 拉起独立进程（仍不依赖 DSH）。 |
| `cmd_stop` | function | 413 | `def cmd_stop(args: argparse.Namespace) -> int`  |
| `cmd_authority` | function | 438 | `def cmd_authority(args: argparse.Namespace) -> int`  |
| `cmd_adopt` | function | 481 | `def cmd_adopt(args: argparse.Namespace) -> int`  |
| `cmd_component` | function | 519 | `def cmd_component(args: argparse.Namespace) -> int`  |
| `cmd_bootstrap` | function | 576 | `def cmd_bootstrap(args: argparse.Namespace) -> int`  |
| `cmd_memory_adoption` | function | 620 | `def cmd_memory_adoption(args: argparse.Namespace) -> int`  |
| `main` | function | 630 | `def main(argv: list[str] \| None=None) -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cli`
- `cognitive_memory.cli.cmd_backup`
- `cognitive_memory.cli.cmd_health`
- `cognitive_memory.cli.cmd_restore`
- `cognitive_memory.components.manager`
- `cognitive_memory.components.manager.ComponentManager`
- `cognitive_memory.components.profiles`
- `cognitive_memory.components.profiles.list_profiles`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.AuthorityTransitionError`
- `cognitive_memory.governance.cutover`
- `cognitive_memory.governance.cutover.execute_cutover`
- `cognitive_memory.governance.cutover.preview_cutover`
- `cognitive_memory.main`
- `cognitive_memory.main.main`
- `cognitive_memory.migration.export_interchange`
- `cognitive_memory.migration.export_interchange.export_interchange_jsonl`
- `cognitive_memory.migration.export_interchange.memories_to_interchange`
- `cognitive_memory.migration.manager`
- `cognitive_memory.migration.manager.cli_action`
- `cognitive_memory.node_config`
- `cognitive_memory.node_config.load_node_config`
- `cognitive_memory.node_config.resolve_token`
- `cognitive_memory.node_config.write_default_config`
- `cognitive_memory.onboarding`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.MEMORY_BANK_NAME`
- `cognitive_memory.storage.paths.copy_memory_bank`
- `cognitive_memory.storage.paths.default_data_root`
- `cognitive_memory.storage.paths.ensure_layout`
- `cognitive_memory.storage.paths.legacy_dsh_data_root`
- `cognitive_memory.storage.paths.migration_status`
- `ctypes`
- `httpx`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `signal`
- `subprocess`
- `sys`
- `time`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory](__init__.md)
- [cognitive_memory.bootstrap](bootstrap.md)
- [cognitive_memory.cli](cli.md)
- [cognitive_memory.components.manager](components/manager.md)
- [cognitive_memory.components.profiles](components/profiles.md)
- [cognitive_memory.governance.authority](governance/authority.md)
- [cognitive_memory.governance.cutover](governance/cutover.md)
- [cognitive_memory.main](main.md)
- [cognitive_memory.migration.export_interchange](migration/export_interchange.md)
- [cognitive_memory.migration.manager](migration/manager.md)
- [cognitive_memory.node_config](node_config.md)
- [cognitive_memory.onboarding](onboarding.md)
- [cognitive_memory.storage.paths](storage/paths.md)

## 5. 被谁使用

- [mnemosyne_clean_install_e62](../../service-scripts/mnemosyne_clean_install_e62.md)
- [unit.test_node_cli](../../tests/unit/test_node_cli.md)
- [unit.test_node_config](../../tests/unit/test_node_config.md)

## 6. 契约事实

### 配置键

- `data_dir`
- `enable`


## 7. 关联测试

- [unit.test_node_cli](../../tests/unit/test_node_cli.md)
- [unit.test_node_config](../../tests/unit/test_node_config.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/node_cli.py`](../../../../service/src/cognitive_memory/node_cli.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
