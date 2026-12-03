# unit.test_off_policy_evaluation

> 自动生成组件文档 · 源文件 [`service/tests/unit/test_off_policy_evaluation.py`](../../../../service/tests/unit/test_off_policy_evaluation.py) · 30 行 · hash `7351e2963df7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/unit/test_off_policy_evaluation.md` |
| 源码路径 | `service/tests/unit/test_off_policy_evaluation.py` |
| 模块 | `unit.test_off_policy_evaluation` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 30 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `rows` | function | 5 | `def rows()`  |
| `test_known_policy_values` | function | 12 | `def test_known_policy_values()`  |
| `test_missing_or_unsupported_propensity_is_insufficient` | function | 22 | `def test_missing_or_unsupported_propensity_is_insufficient()`  |

## 4. 导入与依赖

原始导入：

- `cognitive_memory.strategy.evaluation`
- `cognitive_memory.strategy.evaluation.evaluate_policy`
- `pytest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.strategy.evaluation](../../service/cognitive_memory/strategy/evaluation.md)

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

直接打开 [`service/tests/unit/test_off_policy_evaluation.py`](../../../../service/tests/unit/test_off_policy_evaluation.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
