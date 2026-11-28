# mnemosyne_readiness_suite

> 自动生成组件文档 · 源文件 [`service/scripts/mnemosyne_readiness_suite.py`](../../../service/scripts/mnemosyne_readiness_suite.py) · 249 行 · hash `ed9bbc997432`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/mnemosyne_readiness_suite.md` |
| 源码路径 | `service/scripts/mnemosyne_readiness_suite.py` |
| 模块 | `mnemosyne_readiness_suite` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 249 |

## 2. 职责

Phase 6 Readiness 最小套件：同目录跑通 G1/G3/G4/G5/G6/G7 证据点。

用法：
  set PYTHONPATH=src
  py -3 scripts/mnemosyne_readiness_suite.py
  py -3 scripts/mnemosyne_readiness_suite.py --keep

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 18 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `SRC` | constant | 19 | `SRC = ROOT / 'src'`  |
| `main` | function | 24 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `argparse`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.components.manager`
- `cognitive_memory.components.manager.ComponentManager`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.ObservationIn`
- `cognitive_memory.governance`
- `cognitive_memory.governance.cutover`
- `cognitive_memory.governance.cutover.execute_cutover`
- `cognitive_memory.governance.cutover.preview_cutover`
- `cognitive_memory.governance.policy`
- `cognitive_memory.identity`
- `cognitive_memory.identity.issue_grant`
- `cognitive_memory.identity.register_agent`
- `cognitive_memory.identity.require_agent_access`
- `cognitive_memory.identity.revoke_grant`
- `cognitive_memory.ingestion`
- `cognitive_memory.ingestion.ingest_observation`
- `cognitive_memory.migration.staging`
- `cognitive_memory.migration.staging.StagingStore`
- `cognitive_memory.migration.staging.approve_batch`
- `cognitive_memory.migration.staging.commit_batch`
- `cognitive_memory.migration.staging.preview_batch`
- `cognitive_memory.sdk`
- `cognitive_memory.sdk.MnemosyneClient`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.components.manager](../service/cognitive_memory/components/manager.md)
- [cognitive_memory.domain.models](../service/cognitive_memory/domain/models.md)
- [cognitive_memory.governance](../service/cognitive_memory/governance/__init__.md)
- [cognitive_memory.governance.cutover](../service/cognitive_memory/governance/cutover.md)
- [cognitive_memory.governance.policy](../service/cognitive_memory/governance/policy.md)
- [cognitive_memory.identity](../service/cognitive_memory/identity/__init__.md)
- [cognitive_memory.ingestion](../service/cognitive_memory/ingestion/__init__.md)
- [cognitive_memory.migration.staging](../service/cognitive_memory/migration/staging.md)
- [cognitive_memory.sdk](../service/cognitive_memory/sdk/__init__.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/mnemosyne_readiness_suite.py`](../../../service/scripts/mnemosyne_readiness_suite.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
