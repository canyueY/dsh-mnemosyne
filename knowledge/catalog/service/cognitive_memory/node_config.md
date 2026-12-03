# cognitive_memory.node_config

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/node_config.py`](../../../../service/src/cognitive_memory/node_config.py) · 234 行 · hash `91b9503bf5e0`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/node_config.md` |
| 源码路径 | `service/src/cognitive_memory/node_config.py` |
| 模块 | `cognitive_memory.node_config` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 234 |

## 2. 职责

E1.3 Node 独立配置边界（不依赖 DSH）。

优先级（高 → 低）：
  CLI 显式参数 > 环境变量 > 配置文件 > 内置默认

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `NodeConfig` | class | 59 | `class NodeConfig`  |
| `NodeConfig.node_id` | method | 64 | `def node_id(self) -> str`  |
| `NodeConfig.host` | method | 68 | `def host(self) -> str`  |
| `NodeConfig.port` | method | 72 | `def port(self) -> int`  |
| `NodeConfig.data_dir` | method | 79 | `def data_dir(self) -> str`  |
| `NodeConfig.token_env` | method | 84 | `def token_env(self) -> str`  |
| `NodeConfig.remote_access` | method | 88 | `def remote_access(self) -> str`  |
| `NodeConfig.context_budget` | method | 92 | `def context_budget(self) -> dict[str, Any]`  |
| `NodeConfig.call_budget` | method | 97 | `def call_budget(self) -> dict[str, Any]`  |
| `NodeConfig.to_public_dict` | method | 101 | `def to_public_dict(self) -> dict[str, Any]` 不包含密钥；仅结构与来源。 |
| `_deep_merge` | function | 109 | `def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]`  |
| `_load_file` | function | 119 | `def _load_file(path: Path) -> dict[str, Any]`  |
| `validate_config` | function | 136 | `def validate_config(raw: dict[str, Any]) -> list[str]`  |
| `apply_env_overrides` | function | 163 | `def apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]`  |
| `load_node_config` | function | 184 | `def load_node_config(*, config_path: str \| Path \| None=None, data_dir_hint: str \| None=None) -> NodeConfig` 加载配置；若未指定文件，尝试 data_dir/node.config.json。 |
| `write_default_config` | function | 212 | `def write_default_config(path: Path, *, data_dir: str='') -> Path`  |
| `resolve_token` | function | 229 | `def resolve_token(cfg: NodeConfig, cli_token: str='') -> str`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `copy`
- `copy.deepcopy`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`
- `yaml`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [mnemosyne_clean_install_e62](../../service-scripts/mnemosyne_clean_install_e62.md)
- [cognitive_memory.node_cli](node_cli.md)
- [cognitive_memory.onboarding](onboarding.md)
- [unit.test_node_config](../../tests/unit/test_node_config.md)

## 6. 契约事实

### 配置键

- `data_dir`


## 7. 关联测试

- [unit.test_node_config](../../tests/unit/test_node_config.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/node_config.py`](../../../../service/src/cognitive_memory/node_config.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
