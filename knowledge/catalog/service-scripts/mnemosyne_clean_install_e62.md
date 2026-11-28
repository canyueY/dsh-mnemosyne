# mnemosyne_clean_install_e62

> 自动生成组件文档 · 源文件 [`service/scripts/mnemosyne_clean_install_e62.py`](../../../service/scripts/mnemosyne_clean_install_e62.py) · 131 行 · hash `3d26108e8660`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/mnemosyne_clean_install_e62.md` |
| 源码路径 | `service/scripts/mnemosyne_clean_install_e62.py` |
| 模块 | `mnemosyne_clean_install_e62` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 131 |

## 2. 职责

E6.2 干净环境安装验收：独立目录 → config init → doctor → write → health → stop。

用法（仓库根）：
  py -3 scripts/mnemosyne_clean_install_e62.py
  py -3 scripts/mnemosyne_clean_install_e62.py --archive

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 18 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `CM_SRC` | constant | 19 | `CM_SRC = ROOT / 'src'`  |
| `main` | function | 22 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.entity`
- `cognitive_memory.domain.entity.upsert_entity`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.domain.models.SourceKind`
- `cognitive_memory.node_cli`
- `cognitive_memory.node_cli.cmd_doctor`
- `cognitive_memory.node_config`
- `cognitive_memory.node_config.write_default_config`
- `json`
- `pathlib`
- `pathlib.Path`
- `shutil`
- `sys`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.domain.entity](../service/cognitive_memory/domain/entity.md)
- [cognitive_memory.domain.models](../service/cognitive_memory/domain/models.md)
- [cognitive_memory.node_cli](../service/cognitive_memory/node_cli.md)
- [cognitive_memory.node_config](../service/cognitive_memory/node_config.md)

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

直接打开 [`service/scripts/mnemosyne_clean_install_e62.py`](../../../service/scripts/mnemosyne_clean_install_e62.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
