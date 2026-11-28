# contract.test_openapi_contract

> 自动生成组件文档 · 源文件 [`service/tests/contract/test_openapi_contract.py`](../../../../service/tests/contract/test_openapi_contract.py) · 59 行 · hash `7b1d989d9fba`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/tests/contract/test_openapi_contract.md` |
| 源码路径 | `service/tests/contract/test_openapi_contract.py` |
| 模块 | `contract.test_openapi_contract` |
| 分类 | `tests` |
| 文档类型 | `test` |
| 行数 | 59 |

## 2. 职责

_源码没有模块级 docstring；以符号和依赖为准。_

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `ROOT` | constant | 8 | `ROOT = Path(__file__).resolve().parents[2]`  |
| `OPENAPI` | constant | 9 | `OPENAPI = ROOT / 'schemas' / 'openapi.v1.yaml'`  |
| `REQUIRED_PATHS` | constant | 12 | `REQUIRED_PATHS = {'/health', '/observations', '/memories', '/memories/search', '/feedback', '/contract', '/banks', '/authority', '/authority/cutover/preview', '/evidence', '/ide`  |
| `test_openapi_file_exists` | function | 32 | `def test_openapi_file_exists() -> None`  |
| `test_openapi_contains_required_paths` | function | 36 | `def test_openapi_contains_required_paths() -> None`  |
| `test_event_contract_versioned` | function | 49 | `def test_event_contract_versioned() -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `cognitive_memory.events.contract`
- `cognitive_memory.events.contract.EVENT_CONTRACT_VERSION`
- `cognitive_memory.events.contract.PUBLIC_EVENT_TYPES`
- `cognitive_memory.events.contract.validate_event_type`
- `pathlib`
- `pathlib.Path`
- `pytest`

内部依赖（可在知识库中跳转）：

- [cognitive_memory.events.contract](../../service/cognitive_memory/events/contract.md)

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

直接打开 [`service/tests/contract/test_openapi_contract.py`](../../../../service/tests/contract/test_openapi_contract.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
