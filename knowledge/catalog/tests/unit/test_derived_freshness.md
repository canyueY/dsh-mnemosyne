# unit.test_derived_freshness

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_derived_freshness.py`](../../../../service/tests/unit/test_derived_freshness.py) · 217 行 · hash `672e991c80c5`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_derived_freshness.md` |
| 源码路径 | `service/tests/unit/test_derived_freshness.py` |
| 模块 | `unit.test_derived_freshness` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 217 |

## 2. 职责

E02 AC05–AC09：派生新鲜度、撤回、tombstone、环路、版本竞态。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `DerivedFreshnessTests` | class | 14 | `class DerivedFreshnessTests`  |
| `DerivedFreshnessTests.setUp` | method | 15 | `def setUp(self) -> None`  |
| `DerivedFreshnessTests.tearDown` | method | 22 | `def tearDown(self) -> None`  |
| `DerivedFreshnessTests.test_ac05` | method | 26 | `def test_ac05(self) -> None` 源修订至 rev2 且重建失败 → 旧派生物不可作当前证据。 |
| `DerivedFreshnessTests.test_ac06` | method | 56 | `def test_ac06(self) -> None` 撤回一条证据后重审；其他独立支持保留。 |
| `DerivedFreshnessTests.test_ac07` | method | 107 | `def test_ac07(self) -> None` 授权删除留 tombstone → 重复导入被拒，来源不可核验。 |
| `DerivedFreshnessTests.test_ac08` | method | 141 | `def test_ac08(self) -> None` A↔B 依赖环 → dependency_cycle，不可 verified。 |
| `DerivedFreshnessTests.test_ac09` | method | 188 | `def test_ac09(self) -> None` 检查后源变更 → 提交时重查，结果不能 chosen。 |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.bootstrap`
- `cognitive_memory.bootstrap.build_context`
- `cognitive_memory.claims.store`
- `cognitive_memory.claims.store.ClaimStore`
- `cognitive_memory.domain.models`
- `cognitive_memory.domain.models.MemoryProposeIn`
- `cognitive_memory.domain.models.MemoryStatus`
- `cognitive_memory.domain.models.MemoryType`
- `cognitive_memory.evidence.derivation`
- `cognitive_memory.evidence.derivation.DerivationStore`
- `cognitive_memory.evidence.object_store`
- `cognitive_memory.evidence.object_store.EvidenceObjectStore`
- `tempfile`
- `unittest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.bootstrap](../../service/cognitive_memory/bootstrap.md)
- [cognitive_memory.claims.store](../../service/cognitive_memory/claims/store.md)
- [cognitive_memory.domain.models](../../service/cognitive_memory/domain/models.md)
- [cognitive_memory.evidence.derivation](../../service/cognitive_memory/evidence/derivation.md)
- [cognitive_memory.evidence.object_store](../../service/cognitive_memory/evidence/object_store.md)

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

直接打开 [`service/tests/unit/test_derived_freshness.py`](../../../../service/tests/unit/test_derived_freshness.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
