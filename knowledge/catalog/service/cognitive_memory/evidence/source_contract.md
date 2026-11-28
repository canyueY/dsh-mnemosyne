# cognitive_memory.evidence.source_contract

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/evidence/source_contract.py`](../../../../../service/src/cognitive_memory/evidence/source_contract.py) · 323 行 · hash `1e13e0744471`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/evidence/source_contract.md` |
| 源码路径 | `service/src/cognitive_memory/evidence/source_contract.py` |
| 模块 | `cognitive_memory.evidence.source_contract` |
| 分类 | `service/evidence` |
| 文档类型 | `service` |
| 行数 | 323 |

## 2. 职责

SourceRef / Coverage 契约（E01）。

扩展 Observation/Evidence 元数据，不另建平行库。
哈希只证明内容一致性；complete 只表示覆盖，不表示内容真实或已 verified。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SourceRole` | class | 18 | `class SourceRole`  |
| `_SOURCE_KIND_TO_ROLE` | constant | 25 | `_SOURCE_KIND_TO_ROLE = {'user_statement': SourceRole.USER_STATEMENT, 'dialog': SourceRole.USER_STATEMENT, 'video_observation': SourceRole.TOOL_OBSERVATION, 'agent_inference': SourceRo`  |
| `Locator` | class | 39 | `class Locator`  |
| `SourceRef` | class | 46 | `class SourceRef`  |
| `Coverage` | class | 58 | `class Coverage`  |
| `Coverage.model_post_init` | method | 64 | `def model_post_init(self, __context: Any) -> None`  |
| `register_certified_producer` | function | 82 | `def register_certified_producer(producer: str) -> None`  |
| `is_certified_producer` | function | 88 | `def is_certified_producer(producer: str) -> bool`  |
| `content_hash_of` | function | 92 | `def content_hash_of(content: str) -> str`  |
| `map_source_role` | function | 96 | `def map_source_role(source_type: str \| None, *, explicit: str \| None=None) -> SourceRole`  |
| `resolve_root_source_id` | function | 106 | `def resolve_root_source_id(*, producer: str, requested_root: str='', source_id: str='', allow_self_attest: bool=False) -> tuple[str, bool]` 返回 (root_source_id, certified_root)。 未认证生产者不得用任意 root_source_id 自证独立性（除非显式 allow_self_attest 兼容旧测）。 |
| `normalize_source_ref` | function | 131 | `def normalize_source_ref(*, source_id: str, root_source_id: str='', revision: str='0', content: str='', content_hash: str='', source_type: str='', source_role: str \| None=None, bank_id: str='personal', producer: str='', locator: dict[str, Any] \| None=None, allow_self_attest: bool=False) -> SourceRef`  |
| `normalize_coverage` | function | 168 | `def normalize_coverage(raw: dict[str, Any] \| Coverage \| None, *, default_modalities: list[str] \| None=None) -> Coverage`  |
| `attach_source_contract` | function | 194 | `def attach_source_contract(metadata: dict[str, Any] \| None, *, source_ref: SourceRef \| dict[str, Any] \| None=None, coverage: Coverage \| dict[str, Any] \| None=None) -> dict[str, Any]`  |
| `support_identity_key` | function | 212 | `def support_identity_key(evidence: dict[str, Any]) -> str` 同源同修订身份：用于独立支持计数（副本不增独立支持）。 |
| `count_independent_supports` | function | 226 | `def count_independent_supports(evidences: list[dict[str, Any]]) -> dict[str, Any]`  |
| `_VISUAL_MODALITIES` | constant | 243 | `_VISUAL_MODALITIES = frozenset({'frame', 'frames', 'video', 'image', 'visual', 'screenshot'})`  |
| `_TEXT_MODALITIES` | constant | 244 | `_TEXT_MODALITIES = frozenset({'text', 'subtitle', 'subtitles', 'caption', 'transcript', 'ocr'})`  |
| `_AUDIO_MODALITIES` | constant | 245 | `_AUDIO_MODALITIES = frozenset({'audio', 'soundtrack', 'speech'})`  |
| `coverage_adequacy` | function | 248 | `def coverage_adequacy(coverage: Coverage \| dict[str, Any] \| None, *, required_modalities: list[str] \| None=None, query_kind: str='') -> dict[str, Any]` 判断覆盖是否足以支持查询目标；不足时不得声称看过画面等。 |
| `extract_source_contract` | function | 310 | `def extract_source_contract(metadata: dict[str, Any] \| None) -> dict[str, Any]`  |
| `dump_json` | function | 321 | `def dump_json(obj: Any) -> str`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `enum`
- `enum.Enum`
- `hashlib`
- `json`
- `pydantic`
- `pydantic.BaseModel`
- `pydantic.Field`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.evidence](__init__.md)
- [cognitive_memory.evidence.object_store](object_store.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [unit.test_derived_freshness](../../../tests/unit/test_derived_freshness.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_source_coverage_contract](../../../tests/unit/test_source_coverage_contract.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/evidence/source_contract.py`](../../../../../service/src/cognitive_memory/evidence/source_contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
