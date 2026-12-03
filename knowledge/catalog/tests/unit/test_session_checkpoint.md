# unit.test_session_checkpoint

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_session_checkpoint.py`](../../../../service/tests/unit/test_session_checkpoint.py) · 146 行 · hash `b6238730868a`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_session_checkpoint.md` |
| 源码路径 | `service/tests/unit/test_session_checkpoint.py` |
| 模块 | `unit.test_session_checkpoint` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 146 |

## 2. 职责

E06 AC22–AC25：会话账本与任务恢复。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SessionCheckpointTests` | class | 13 | `class SessionCheckpointTests`  |
| `SessionCheckpointTests.setUp` | method | 14 | `def setUp(self) -> None`  |
| `SessionCheckpointTests.tearDown` | method | 19 | `def tearDown(self) -> None`  |
| `SessionCheckpointTests.test_ac22` | method | 23 | `def test_ac22(self) -> None` 同会话消息 hook 重放 → 稳定键去重，曝光不增加事实支持。 |
| `SessionCheckpointTests.test_ac23` | method | 55 | `def test_ac23(self) -> None` 压缩/重启恢复：约束保留；助手自报完成不成为验证。 |
| `SessionCheckpointTests.test_ac24` | method | 89 | `def test_ac24(self) -> None` 外部执行超时状态不明 → reconcile_required，禁止盲重试。 |
| `SessionCheckpointTests.test_ac25` | method | 119 | `def test_ac25(self) -> None` 两 Bank 权限不同 → 禁止跨授权范围读取和继承承诺。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.cognition.session_checkpoint`
- `cognitive_memory.cognition.session_checkpoint.SessionLedger`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.cognition.session_checkpoint](../../service/cognitive_memory/cognition/session_checkpoint.md)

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

直接打开 [`service/tests/unit/test_session_checkpoint.py`](../../../../service/tests/unit/test_session_checkpoint.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
