# verify_memory_continuity

> 自动生成组件文档 · 源文件 [`service/scripts/verify_memory_continuity.py`](../../../service/scripts/verify_memory_continuity.py) · 246 行 · hash `bf191d941c65`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/verify_memory_continuity.md` |
| 源码路径 | `service/scripts/verify_memory_continuity.py` |
| 模块 | `verify_memory_continuity` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 246 |

## 2. 职责

E15：临时 Bank 记忆连续性验收（不接受默认生产路径）。

链路：Service 直调 → REST → SDK → 薄宿主适配器（DshHttpAdapter）。
场景：记录 → 重启 → 召回/选择 → 纠正 → 源变更派生失效 → 下一轮回答。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 17 | `ROOT = Path(__file__).resolve().parents[1]`  |
| `_set_validity` | function | 41 | `def _set_validity(db, claim_id: str, *, vf: str \| None, vt: str \| None) -> None`  |
| `run_continuity` | function | 49 | `def run_continuity(data_dir: Path) -> dict`  |
| `main` | function | 233 | `def main() -> int`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.adapters.dsh_http`
- `cognitive_memory.adapters.dsh_http.DshHttpAdapter`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.cognition.answer_selection`
- `cognitive_memory.cognition.answer_selection.AnswerSelectionService`
- `cognitive_memory.cognition.execution_receipts`
- `cognitive_memory.cognition.execution_receipts.ExecutionReceiptStore`
- `cognitive_memory.cognition.execution_receipts.FakeExecutor`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryUpdateIn`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.sdk.client`
- `cognitive_memory.sdk.client.MnemosyneClient`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `json`
- `pathlib`
- `pathlib.Path`
- `sys`
- `tempfile`
- `warnings`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.adapters.dsh_http](../service/cognitive_memory/adapters/dsh_http.md)
- [cognitive_memory.bootstrap](../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../service/cognitive_memory/claims/store.md)
- [cognitive_memory.cognition.answer_selection](../service/cognitive_memory/cognition/answer_selection.md)
- [cognitive_memory.cognition.execution_receipts](../service/cognitive_memory/cognition/execution_receipts.md)
- [cognitive_memory.domain.models](../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.derivation](../service/cognitive_memory/evidence/derivation.md)
- [cognitive_memory.sdk.client](../service/cognitive_memory/sdk/client.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `data_dir`


## 7. 关联测试

- [contract.test_memory_continuity_e2e](../tests/contract/test_memory_continuity_e2e.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/verify_memory_continuity.py`](../../../service/scripts/verify_memory_continuity.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
