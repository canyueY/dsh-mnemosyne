# mnemosyne_claim_ga_check

> 自动生成组件文档 · 源文件 [`service/scripts/mnemosyne_claim_ga_check.py`](../../../service/scripts/mnemosyne_claim_ga_check.py) · 98 行 · hash `12c4023de023`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/mnemosyne_claim_ga_check.md` |
| 源码路径 | `service/scripts/mnemosyne_claim_ga_check.py` |
| 模块 | `mnemosyne_claim_ga_check` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 98 |

## 2. 职责

P7 Claim-stack GA check — import + migrations + default gates LOCKED.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 11 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `SRC` | constant | 12 | `SRC = ROOT / 'src'`  |
| `REQUIRED_MIGRATIONS` | constant | 16 | `REQUIRED_MIGRATIONS = ('009_claims_v1', '010_evidence_objects_v1', '011_tms_v1', '012_strategy_v1', '013_ab_v1', '014_knowledge_v1')`  |
| `REQUIRED_MODULES` | constant | 25 | `REQUIRED_MODULES = ('cognitive_memory.claims.store', 'cognitive_memory.evidence.object_store', 'cognitive_memory.tms.engine', 'cognitive_memory.strategy.strategy_store', 'cognitiv`  |
| `GATES_MUST_LOCK` | constant | 35 | `GATES_MUST_LOCK = ('SCHEMA_MUTATION', 'BANDIT_EXPERIMENT', 'RL_OFFLINE_TRAINING', 'RL_POLICY_DEPLOYMENT', 'ADVANCED_VALUE_EVALUATION', 'AUTONOMOUS_VALUE_ADAPTATION')`  |
| `main` | function | 45 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.capability_gate`
- `cognitive_memory.governance.capability_gate.check_capability`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.migrations`
- `cognitive_memory.storage.migrations.MIGRATIONS`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`
- `tempfile`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.capability_gate](../service/cognitive_memory/governance/capability_gate.md)
- [cognitive_memory.storage.db](../service/cognitive_memory/storage/db.md)
- [cognitive_memory.storage.migrations](../service/cognitive_memory/storage/migrations.md)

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

直接打开 [`service/scripts/mnemosyne_claim_ga_check.py`](../../../service/scripts/mnemosyne_claim_ga_check.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
