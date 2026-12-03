# cognitive_memory.governance.authority

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/authority.py`](../../../../../service/src/cognitive_memory/governance/authority.py) · 158 行 · hash `76b21200a6a8`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/authority.md` |
| 源码路径 | `service/src/cognitive_memory/governance/authority.py` |
| 模块 | `cognitive_memory.governance.authority` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 158 |

## 2. 职责

Adoption Authority 状态机（五态）；禁止双权威默认。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AuthorityState` | class | 12 | `class AuthorityState`  |
| `DEFAULT_STATE` | constant | 52 | `DEFAULT_STATE = AuthorityState.MNEMOSYNE_PRIMARY`  |
| `AuthorityTransitionError` | class | 55 | `class AuthorityTransitionError`  |
| `AuthorityTransitionError.__init__` | method | 56 | `def __init__(self, message: str, *, code: str='authority_transition_denied')`  |
| `_now` | function | 61 | `def _now() -> str`  |
| `ensure_authority_row` | function | 65 | `def ensure_authority_row(db: Any, *, default: AuthorityState=DEFAULT_STATE) -> dict[str, Any]`  |
| `get_authority` | function | 86 | `def get_authority(db: Any) -> dict[str, Any]`  |
| `transition_authority` | function | 90 | `def transition_authority(db: Any, target: str \| AuthorityState, *, reason: str='', allow_dual: bool=False, actor: str='system') -> dict[str, Any]`  |
| `_row` | function | 142 | `def _row(row: Any) -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `datetime`
- `datetime.datetime`
- `datetime.timezone`
- `enum`
- `enum.Enum`
- `json`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

- [cognitive_memory.bootstrap](../bootstrap.md)
- [cognitive_memory.core.service](../core/service.md)
- [cognitive_memory.governance.cutover](cutover.md)
- [cognitive_memory.node_cli](../node_cli.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_cognitive_core](../../../tests/unit/test_cognitive_core.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)
- [unit.test_phase4_migration](../../../tests/unit/test_phase4_migration.md)
- [unit.test_review_fixes_f0x](../../../tests/unit/test_review_fixes_f0x.md)
- [unit.test_theory_loops](../../../tests/unit/test_theory_loops.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/authority.py`](../../../../../service/src/cognitive_memory/governance/authority.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
