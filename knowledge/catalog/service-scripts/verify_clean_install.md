# verify_clean_install

> 自动生成组件文档 · 源文件 [`service/scripts/verify_clean_install.py`](../../../service/scripts/verify_clean_install.py) · 162 行 · hash `16b6dc7695bb`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/service-scripts/verify_clean_install.md` |
| 源码路径 | `service/scripts/verify_clean_install.py` |
| 模块 | `verify_clean_install` |
| 分类 | `service-scripts` |
| 文档类型 | `component` |
| 行数 | 162 |

## 2. 职责

E15：本地构建包 → 临时 venv → import/CLI 最小闭环（不改生产解释器）。

## 3. 公开符号

| 符号 | 类型 | 行 | 签名/说明 |
| --- | --- | ---: | --- |
| `SERVICE_ROOT` | constant | 15 | `SERVICE_ROOT = Path(__file__).resolve().parents[1]`  |
| `REPORT_DIR` | constant | 16 | `REPORT_DIR = SERVICE_ROOT / 'reports'`  |
| `_run` | function | 19 | `def _run(cmd: list[str], *, cwd: Path \| None=None, env: dict \| None=None) -> dict`  |
| `main` | function | 39 | `def main() -> int`  |
| `_write` | function | 148 | `def _write(report: dict) -> None`  |

## 4. 导入与依赖

原始导入：

- `__future__`
- `__future__.annotations`
- `json`
- `os`
- `pathlib`
- `pathlib.Path`
- `subprocess`
- `sys`
- `tempfile`
- `venv`

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `python`


## 7. 关联测试

_没有找到直接引用本模块的测试；分析改动时需要确认是否应补测试。_

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`service/scripts/verify_clean_install.py`](../../../service/scripts/verify_clean_install.py)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
