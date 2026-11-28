# contract.test_answer_selection_adapter_e2e

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_answer_selection_adapter_e2e.py`](../../../../service/tests/contract/test_answer_selection_adapter_e2e.py) · 95 行 · hash `358f18519c23`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_answer_selection_adapter_e2e.md` |
| 源码路径 | `service/tests/contract/test_answer_selection_adapter_e2e.py` |
| 模块 | `contract.test_answer_selection_adapter_e2e` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 95 |

## 2. 职责

E05 AC20–AC21：DSH 薄适配器真实调用答案选择 + 故障降级。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `AnswerSelectionAdapterE2ETests` | class | 20 | `class AnswerSelectionAdapterE2ETests`  |
| `AnswerSelectionAdapterE2ETests.setUp` | method | 21 | `def setUp(self) -> None`  |
| `AnswerSelectionAdapterE2ETests.tearDown` | method | 29 | `def tearDown(self) -> None`  |
| `AnswerSelectionAdapterE2ETests._set_validity` | method | 34 | `def _set_validity(self, claim_id: str, *, vf: str \| None, vt: str \| None) -> None`  |
| `AnswerSelectionAdapterE2ETests.test_ac20` | method | 41 | `def test_ac20(self) -> None` Top1 搜索过时项存在时，选择服务交付当前项与适用范围。 |
| `AnswerSelectionAdapterE2ETests.test_ac21` | method | 73 | `def test_ac21(self) -> None` Node 503/timeout → unavailable，不当作无反证或退回确定性旧事实。 |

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
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.sdk`
- `cognitive_memory.sdk.MnemosyneClient`
- `cognitive_memory.sdk.client`
- `cognitive_memory.sdk.client.MnemosyneClientError`
- `fastapi.testclient`
- `fastapi.testclient.TestClient`
- `tempfile`
- `unittest`
- `unittest.mock`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.adapters.dsh_http](../../service/cognitive_memory/adapters/dsh_http.md)
- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.sdk](../../service/cognitive_memory/sdk/__init__.md)
- [cognitive_memory.sdk.client](../../service/cognitive_memory/sdk/client.md)

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

_本文件没有解析到路由、数据库表或配置键。_

## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 确认它验证的是产品契约，不是仅验证辅助函数。
- 确认 fixture 使用临时 Bank / 临时目录，不触碰真实数据。
- 失败时保留具体断言与错误栈。

## 9. 源码定位

直接打开 [`service/tests/contract/test_answer_selection_adapter_e2e.py`](../../../../service/tests/contract/test_answer_selection_adapter_e2e.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
