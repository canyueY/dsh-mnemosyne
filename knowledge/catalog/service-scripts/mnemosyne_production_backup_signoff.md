# mnemosyne_production_backup_signoff

> 自动生成组件文档 · 源文件 [`service/scripts/mnemosyne_production_backup_signoff.py`](../../../service/scripts/mnemosyne_production_backup_signoff.py) · 386 行 · hash `e758b44edfd5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/mnemosyne_production_backup_signoff.md` |
| 源码路径 | `service/scripts/mnemosyne_production_backup_signoff.py` |
| 模块 | `mnemosyne_production_backup_signoff` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 386 |

## 2. 职责

V8 现网备份签字：对真实 data_dir 做备份 → 独立目录恢复校验（永不覆盖现网）。

安全闸：
  必须同时提供 --i-understand-production 与 --confirm-data-dir <绝对路径>
  --confirm-data-dir 必须与解析后的现网 data_dir 完全一致
  默认禁止向现网 data_dir 执行 restore（无开关可关此保护）

用法（仓库根）：
  py -3 scripts/mnemosyne_production_backup_signoff.py --i-understand-production ^
      --confirm-data-dir "%LOCALAPPDATA%\DSH\cognitive-memory"
  py -3 scripts/mnemosyne_production_backup_signoff.py --i-understand-production ^
      --confirm-data-dir <path> --archive
  # CI / 受控夹具（标记 mode=controlled-fixture，不可冒充现网签字）：
  py -3 scripts/mnemosyne_production_backup_signoff.py --fixture-demo --archive

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 29 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `CM_SRC` | constant | 30 | `CM_SRC = ROOT / 'src'`  |
| `_utc` | function | 33 | `def _utc() -> str`  |
| `_resolve_data_dir` | function | 37 | `def _resolve_data_dir(explicit: str \| None) -> Path`  |
| `_ensure_cm` | function | 46 | `def _ensure_cm() -> None`  |
| `_write_signoff_md` | function | 53 | `def _write_signoff_md(path: Path, report: dict) -> None`  |
| `_run_signoff` | function | 97 | `def _run_signoff(data_dir: Path, *, mode: str, keep: bool, report_path: Path \| None, archive: bool) -> int`  |
| `_finalize` | function | 236 | `def _finalize(report: dict, report_path: Path \| None, archive: bool, keep: bool, base: Path \| None) -> None`  |
| `_seed_fixture` | function | 272 | `def _seed_fixture(base: Path) -> Path`  |
| `main` | function | 310 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cli`
- `cognitive_memory.cli.cmd_backup`
- `cognitive_memory.cli.cmd_restore`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.default_data_root`
- `cognitive_memory.storage.paths.ensure_layout`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `shutil`
- `sys`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cli](../service/cognitive_memory/cli.md)
- [cognitive_memory.domain.models](../service/cognitive_memory/domain/models.md)
- [cognitive_memory.storage.paths](../service/cognitive_memory/storage/paths.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `data_dir`


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/mnemosyne_production_backup_signoff.py`](../../../service/scripts/mnemosyne_production_backup_signoff.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
