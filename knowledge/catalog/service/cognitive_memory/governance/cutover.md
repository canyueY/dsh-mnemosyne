# cognitive_memory.governance.cutover

> 自动生成组件文档 · 源文件 [`service/src/cognitive_memory/governance/cutover.py`](../../../../../service/src/cognitive_memory/governance/cutover.py) · 167 行 · hash `abec03130776`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service/cognitive_memory/governance/cutover.md` |
| 源码路径 | `service/src/cognitive_memory/governance/cutover.py` |
| 模块 | `cognitive_memory.governance.cutover` |
| 分类 | `service/governance` |
| 文档类型 | `service` |
| 行数 | 167 |

## 2. 职责

Adoption Cutover：预览 → 确认 → Authority 切换（禁止默认 dual）。

典型路径：external_authoritative → importing → mnemosyne_primary
已是 mnemosyne_primary 时 preview 标 ready；切 dual 必须 allow_dual。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `preview_cutover` | function | 20 | `def preview_cutover(service: Any) -> dict[str, Any]`  |
| `execute_cutover` | function | 81 | `def execute_cutover(service: Any, *, target: str \| None=None, confirm: bool=False, allow_dual: bool=False, reason: str='', actor: str='cutover') -> dict[str, Any]`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.governance.authority`
- `cognitive_memory.governance.authority.AuthorityState`
- `cognitive_memory.governance.authority.AuthorityTransitionError`
- `cognitive_memory.governance.authority.get_authority`
- `cognitive_memory.governance.authority.transition_authority`
- `typing`
- `typing.Any`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.governance.authority](authority.md)

## 5. 被谁使用

- [mnemosyne_readiness_suite](../../../service-scripts/mnemosyne_readiness_suite.md)
- [cognitive_memory.api.app](../api/app.md)
- [cognitive_memory.governance](__init__.md)
- [cognitive_memory.node_cli](../node_cli.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

- [contract.test_openapi_contract](../../../tests/contract/test_openapi_contract.md)
- [contract.test_standalone_consumer_e2e](../../../tests/contract/test_standalone_consumer_e2e.md)
- [unit.test_cutover](../../../tests/unit/test_cutover.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/src/cognitive_memory/governance/cutover.py`](../../../../../service/src/cognitive_memory/governance/cutover.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
