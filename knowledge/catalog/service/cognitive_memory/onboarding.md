# cognitive_memory.onboarding

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/onboarding.py`](../../../../service/src/cognitive_memory/onboarding.py) · 240 行 · hash `d48e84b463f1`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/onboarding.md` |
| 源码路径 | `service/src/cognitive_memory/onboarding.py` |
| 模块 | `cognitive_memory.onboarding` |
| 分类 | `service/cognitive_memory` |
| 文档类型 | `service` |
| 行数 | 240 |

## 2. 职责

Local bootstrap lifecycle. Planning is read-only; mutation requires a bound plan.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MANIFEST_VERSION` | constant | 15 | `MANIFEST_VERSION = 'mnemosyne.bootstrap.v1'`  |
| `__getattr__` | function | 18 | `def __getattr__(name)`  |
| `digest` | function | 25 | `def digest(value)`  |
| `source_digest` | function | 29 | `def source_digest()`  |
| `manifest` | function | 35 | `def manifest()`  |
| `diagnose` | function | 52 | `def diagnose(data_dir, target='standalone')`  |
| `_hash_file` | function | 76 | `def _hash_file(path)`  |
| `plan_install` | function | 80 | `def plan_install(data_dir, *, target='standalone', upgrade=False)`  |
| `node_running` | function | 95 | `def node_running(root)`  |
| `verify` | function | 123 | `def verify(data_dir)` Check target read-only and exercise the code in a separate disposable bank. |
| `install` | function | 160 | `def install(plan, *, confirm=False)`  |
| `rollback` | function | 212 | `def rollback(data_dir, receipt_id, *, confirm=False)`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.node_config`
- `cognitive_memory.node_config.write_default_config`
- `cognitive_memory.onboarding_contract`
- `cognitive_memory.onboarding_contract.BootstrapManifest`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.paths`
- `cognitive_memory.storage.paths.ensure_layout`
- `copy`
- `copy.deepcopy`
- `ctypes`
- `ctypes.wintypes`
- `hashlib`
- `importlib.metadata`
- `importlib.util`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `re`
- `shutil`
- `sqlite3`
- `sys`
- `tempfile`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](bootstrap.md)
- [cognitive_memory.domain.models](domain/models.md)
- [cognitive_memory.node_config](node_config.md)
- [cognitive_memory.onboarding_contract](onboarding_contract.md)
- [cognitive_memory.storage.db](storage/db.md)
- [cognitive_memory.storage.paths](storage/paths.md)

## 5. 被谁使用

- [export_bootstrap_manifest](../../service-scripts/export_bootstrap_manifest.md)
- [cognitive_memory.node_cli](node_cli.md)
- [cognitive_memory.storage.paths](storage/paths.md)
- [cognitive_memory.tracing.health_probes](tracing/health_probes.md)
- [unit.test_bootstrap_lifecycle](../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_upgrade_compatibility](../../tests/unit/test_upgrade_compatibility.md)

## 6. 契约事实

### 配置键

- `data_dir`
- `python`


## 7. 关联测试

- [unit.test_bootstrap_lifecycle](../../tests/unit/test_bootstrap_lifecycle.md)
- [unit.test_upgrade_compatibility](../../tests/unit/test_upgrade_compatibility.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/onboarding.py`](../../../../service/src/cognitive_memory/onboarding.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
