# cognitive_memory.migration_spike.runner

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/migration_spike/runner.py`](../../../../../service/src/cognitive_memory/migration_spike/runner.py) · 241 行 · hash `702013a5dc36`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/migration_spike/runner.md` |
| 源码路径 | `service/src/cognitive_memory/migration_spike/runner.py` |
| 模块 | `cognitive_memory.migration_spike.runner` |
| 分类 | `service/migration_spike` |
| 文档类型 | `service` |
| 行数 | 241 |

## 2. 职责

Run P0.5 spike: sample → parse → provenance/security assessment → report files.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_now` | function | 17 | `def _now() -> str`  |
| `assess_provenance` | function | 21 | `def assess_provenance(sample: dict[str, Any]) -> dict[str, Any]` Map legacy memory_evidence presence to provenance_status — never invent sources. |
| `assess_security` | function | 51 | `def assess_security(sample: dict[str, Any]) -> dict[str, Any]`  |
| `SpikeReport` | class | 74 | `class SpikeReport`  |
| `SpikeReport.to_dict` | method | 83 | `def to_dict(self) -> dict[str, Any]`  |
| `_compute_stats` | function | 93 | `def _compute_stats(results: list[dict[str, Any]]) -> dict[str, Any]`  |
| `run_spike` | function | 146 | `def run_spike(db_path: str \| Path, out_dir: str \| Path, *, per_stratum: int=10, total_target: int=100) -> SpikeReport`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.claims.normalize`
- `cognitive_memory.claims.normalize.normalized_hash`
- `cognitive_memory.claims.parser`
- `cognitive_memory.claims.parser.parse_memory_text`
- `cognitive_memory.migration_spike.sampler`
- `cognitive_memory.migration_spike.sampler.sample_memories`
- `dataclasses`
- `dataclasses.dataclass`
- `dataclasses.field`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `pathlib`
- `pathlib.Path`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.claims.normalize](../claims/normalize.md)
- [cognitive_memory.claims.parser](../claims/parser.md)
- [cognitive_memory.migration_spike.sampler](sampler.md)

## 5. 被谁使用

- [cognitive_memory.migration.claim_dry_run](../migration/claim_dry_run.md)
- [cognitive_memory.migration.claim_trial](../migration/claim_trial.md)
- [cognitive_memory.migration_spike](__init__.md)
- [cognitive_memory.migration_spike.cli](cli.md)
- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_migration_spike_sampler](../../../tests/unit/test_migration_spike_sampler.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/migration_spike/runner.py`](../../../../../service/src/cognitive_memory/migration_spike/runner.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
