# cognitive_memory.tracing.health_probes

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/tracing/health_probes.py`](../../../../../service/src/cognitive_memory/tracing/health_probes.py) · 468 行 · hash `74819a6be03f`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/tracing/health_probes.md` |
| 源码路径 | `service/src/cognitive_memory/tracing/health_probes.py` |
| 模块 | `cognitive_memory.tracing.health_probes` |
| 分类 | `service/tracing` |
| 文档类型 | `service` |
| 行数 | 468 |

## 2. 职责

认知健康探针（E08）。

默认只读/无破坏；写探针仅进专用隔离目录或显式测试命名空间。
维度状态：OK | WARN | ERROR | PENDING | UNKNOWN。
保存状态字段 ≠ 已验证真实读写/索引/worker。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `STATUSES` | constant | 21 | `STATUSES = ('OK', 'WARN', 'ERROR', 'PENDING', 'UNKNOWN')`  |
| `_now` | function | 24 | `def _now() -> str`  |
| `_dim` | function | 28 | `def _dim(name: str, status: str, *, detail: str='', evidence: dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `CognitiveHealthProbes` | class | 45 | `class CognitiveHealthProbes`  |
| `CognitiveHealthProbes.__init__` | method | 46 | `def __init__(self, db: Database, *, data_dir: str \| Path \| None=None) -> None`  |
| `CognitiveHealthProbes.probe` | method | 50 | `def probe(self, *, include_write_probe: bool=False, write_probe_namespace: str \| None=None) -> dict[str, Any]`  |
| `CognitiveHealthProbes.explain` | method | 86 | `def explain(self, *, subject: str='health', ref_id: str \| None=None) -> dict[str, Any]` 来源/状态/变更/预算的结构化解释 + 简洁人类文本。 |
| `CognitiveHealthProbes._aggregate` | method | 132 | `def _aggregate(self, dims: list[dict[str, Any]]) -> str`  |
| `CognitiveHealthProbes._human_summary` | method | 140 | `def _human_summary(self, overall: str, dims: list[dict[str, Any]]) -> str`  |
| `CognitiveHealthProbes._probe_api_readable` | method | 147 | `def _probe_api_readable(self) -> dict[str, Any]`  |
| `CognitiveHealthProbes._probe_schema_migrations` | method | 155 | `def _probe_schema_migrations(self) -> dict[str, Any]`  |
| `CognitiveHealthProbes._probe_fts_index` | method | 182 | `def _probe_fts_index(self) -> dict[str, Any]` 索引陈旧/缺失 → WARN/ERROR，不全绿。 |
| `CognitiveHealthProbes._probe_source_availability` | method | 234 | `def _probe_source_availability(self) -> dict[str, Any]`  |
| `CognitiveHealthProbes._probe_queue_and_worker` | method | 264 | `def _probe_queue_and_worker(self) -> dict[str, Any]` 任务 pending 无 worker 回执 → PENDING/UNKNOWN，不把无报错当完成。 |
| `CognitiveHealthProbes._probe_write_isolated` | method | 325 | `def _probe_write_isolated(self, *, namespace: str \| None=None) -> dict[str, Any]` 写探针只进临时/显式测试命名空间，不改用户 Bank。 |
| `CognitiveHealthProbes.simulate_stale_index` | method | 365 | `def simulate_stale_index(self) -> None` 测试辅助：制造索引陈旧（仅测用）。 |
| `CognitiveHealthProbes.simulate_write_unavailable` | method | 374 | `def simulate_write_unavailable(self) -> None` 测试辅助：标记写不可用（只读连接语义用 pragma 模拟）。 |
| `clean_bank_lifecycle` | function | 381 | `def clean_bank_lifecycle(data_dir: str \| Path) -> dict[str, Any]` 临时 Bank：完整记录、重启、纠正、失效、再查询（AC30）。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.domain.models.SearchQuery`
- `cognitive_memory.onboarding`
- `cognitive_memory.onboarding.install`
- `cognitive_memory.onboarding.plan_install`
- `cognitive_memory.onboarding.verify`
- `cognitive_memory.storage.db`
- `cognitive_memory.storage.db.Database`
- `cognitive_memory.storage.migrations`
- `cognitive_memory.storage.migrations.MIGRATIONS`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `json`
- `pathlib`
- `pathlib.Path`
- `sqlite3`
- `tempfile`
- `typing`
- `typing.Any`
- `uuid`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.domain.models](../domain/models.md)
- [cognitive_memory.onboarding](../onboarding.md)
- [cognitive_memory.storage.db](../storage/db.md)
- [cognitive_memory.storage.migrations](../storage/migrations.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.core.service](../core/service.md)
- [contract.test_clean_bank_lifecycle](../../../tests/contract/test_clean_bank_lifecycle.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)

## 6. 契约事实

### 配置键

- `data_dir`


## 7. 关联测试

- [contract.test_clean_bank_lifecycle](../../../tests/contract/test_clean_bank_lifecycle.md)
- [unit.test_cognitive_health_probes](../../../tests/unit/test_cognitive_health_probes.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/tracing/health_probes.py`](../../../../../service/src/cognitive_memory/tracing/health_probes.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
