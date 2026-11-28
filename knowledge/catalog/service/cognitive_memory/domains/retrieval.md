# cognitive_memory.domains.retrieval

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/domains/retrieval.py`](../../../../../service/src/cognitive_memory/domains/retrieval.py) · 86 行 · hash `96b6839d01c8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/domains/retrieval.md` |
| 源码路径 | `service/src/cognitive_memory/domains/retrieval.py` |
| 模块 | `cognitive_memory.domains.retrieval` |
| 分类 | `service/domains` |
| 文档类型 | `service` |
| 行数 | 86 |

## 2. 职责

Domain-aware retrieval gate — music catalog must not pollute unrelated context.

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `MUSIC_INTENT_RE` | constant | 9 | `MUSIC_INTENT_RE = re.compile('(音乐\|听歌\|听的歌\|歌曲\|单曲\|专辑\|歌单\|网易云\|播放\|点歌\|歌手\|乐队\|曲风\|旋律\|首歌\|几首\|放首\|来首\|BGM\|bgm\|playlist\|album\|artist\|track\|song\|music\|spotify\|netease)', re.I)`  |
| `detect_music_intent` | function | 17 | `def detect_music_intent(query: str) -> bool`  |
| `_memory_domain` | function | 21 | `def _memory_domain(meta: dict[str, Any] \| None) -> str`  |
| `apply_domain_gate` | function | 31 | `def apply_domain_gate(memories: Iterable[Any], *, domain: str \| None=None, query: str='') -> list[Any]` Filter memories by domain. Rules: - domain=music (explicit) → keep music + undomain'd (generic) hits - domain set to other → exclude music - domain empty + no m… |
| `boost_music_domain` | function | 74 | `def boost_music_domain(memories: list[Any], *, query: str='', domain: str \| None=None) -> list[Any]` Stable sort: music-domain memories first when music intent / domain=music. |

### `apply_domain_gate`

Filter memories by domain.

Rules:
- domain=music (explicit) → keep music + undomain'd (generic) hits
- domain set to other → exclude music
- domain empty + no music intent → exclude music-tagged memories
- domain empty + music intent → keep all (music boosted later by caller if needed)

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `re`
- `typing`
- `typing.Any`
- `typing.Iterable`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.domains](__init__.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [service/tests/fixtures/music_domain_pack.v1.json](../../../tests/fixtures/music_domain_pack.v1.md)
- [recovery.test_consumer_watermarks](../../../tests/recovery/test_consumer_watermarks.md)
- [unit.test_context_envelope_budget](../../../tests/unit/test_context_envelope_budget.md)
- [unit.test_experience_loop](../../../tests/unit/test_experience_loop.md)
- [unit.test_mnemosyne_emotion](../../../tests/unit/test_mnemosyne_emotion.md)
- [unit.test_music_domain_pack](../../../tests/unit/test_music_domain_pack.md)
- [unit.test_p3_live_eval](../../../tests/unit/test_p3_live_eval.md)
- [unit.test_p3_semantic_sidepath](../../../tests/unit/test_p3_semantic_sidepath.md)
- [unit.test_retrieval_fusion](../../../tests/unit/test_retrieval_fusion.md)
- [unit.test_retrieval_planner](../../../tests/unit/test_retrieval_planner.md)
- [unit.test_retrieval_quality_ma](../../../tests/unit/test_retrieval_quality_ma.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_runtime_cost_ledger](../../../tests/unit/test_runtime_cost_ledger.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/domains/retrieval.py`](../../../../../service/src/cognitive_memory/domains/retrieval.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
