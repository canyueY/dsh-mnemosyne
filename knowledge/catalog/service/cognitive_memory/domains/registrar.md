# cognitive_memory.domains.registrar

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domains/registrar.py`](../../../../../service/src/cognitive_memory/domains/registrar.py) · 216 行 · hash `d8ed2904ca98`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domains/registrar.md` |
| 源码路径 | `service/src/cognitive_memory/domains/registrar.py` |
| 模块 | `cognitive_memory.domains.registrar` |
| 分类 | `service/domains` |
| 文档类型 | `service` |
| 行数 | 216 |

## 2. 职责

Idempotent domain pack registration via CognitiveSchema.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `_compat_payload` | function | 12 | `def _compat_payload(existing: dict[str, Any], desired: dict[str, Any]) -> bool` Same id + same domain_id + compatible kind → reuse; else conflict. |
| `register_domain_pack` | function | 29 | `def register_domain_pack(service: Any, pack: DomainPack \| Path \| str \| dict[str, Any], *, actor: str='domain_registrar') -> dict[str, Any]` Register Music (or other) domain ontology. Does NOT import user data. Returns created / reused / conflicts / schema_ids. Conflicts produce CognitiveChangePlan e… |
| `_maybe_change_plan` | function | 155 | `def _maybe_change_plan(service: Any, pack: DomainPack, schema_id: str, existing: dict[str, Any], desired: dict[str, Any], actor: str) -> None`  |
| `queue_pending_domain_pack` | function | 194 | `def queue_pending_domain_pack(data_dir: Path \| str, pack_path: Path \| str) -> Path` When Node service is offline at install time, queue pack for later registration. |
| `drain_pending_domain_packs` | function | 204 | `def drain_pending_domain_packs(service: Any, data_dir: Path \| str) -> list[dict[str, Any]]`  |

### `register_domain_pack`

Register Music (or other) domain ontology. Does NOT import user data.

Returns created / reused / conflicts / schema_ids.
Conflicts produce CognitiveChangePlan entries (dry audit) when possible.

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.domains.pack`
- `cognitive_memory.domains.pack.DomainPack`
- `cognitive_memory.domains.pack.DomainPackError`
- `cognitive_memory.domains.pack.load_domain_pack`
- `json`
- `pathlib`
- `pathlib.Path`
- `tempfile`
- `tempfile.NamedTemporaryFile`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.domains.pack](pack.md)

## 5. 被谁使用

- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.components.manager](../components/manager.md)
- [cognitive_memory.domains](__init__.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domains/registrar.py`](../../../../../service/src/cognitive_memory/domains/registrar.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
