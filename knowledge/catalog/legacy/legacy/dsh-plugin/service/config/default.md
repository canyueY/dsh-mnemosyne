# legacy/dsh-plugin/service/config/default.yaml

> 自动生成组件文档 · 源文件 [`legacy/dsh-plugin/service/config/default.yaml`](../../../../../../../legacy/dsh-plugin/service/config/default.yaml) · 20 行 · hash `cc82b0582ad7`

## 1. 定位

| 项 | 值 |
| --- | --- |
| 组件路径 | `catalog/legacy/legacy/dsh-plugin/service/config/default.md` |
| 源码路径 | `legacy/dsh-plugin/service/config/default.yaml` |
| 模块 | `-` |
| 分类 | `legacy` |
| 文档类型 | `component` |
| 行数 | 20 |

## 2. 职责

default.yaml configuration

## 3. 公开符号

_本文件没有可解析的顶层符号。_

## 4. 导入与依赖

_无显式导入。_

内部依赖（可在知识库中跳转）：

_没有解析到内部模块依赖。_

## 5. 被谁使用

_当前没有其它生成文档直接导入本模块；它可能是入口、测试、配置或动态加载模块。_

## 6. 契约事实

### 配置键

- `access_token_env`
- `api_prefix`
- `data_dir`
- `dispatcher`
- `fast_path`
- `host`
- `log_level`
- `port`
- `slow_path`
- `vector_index`


## 7. 关联测试

- [cognitive.test_golden_samples](../../../../../tests/cognitive/test_golden_samples.md)
- [contract.test_clean_bank_lifecycle](../../../../../tests/contract/test_clean_bank_lifecycle.md)
- [service/tests/fixtures/music_domain_pack.v1.json](../../../../../tests/fixtures/music_domain_pack.v1.md)
- [security.test_policy_enforcement](../../../../../tests/security/test_policy_enforcement.md)
- [unit.test_cognitive_core](../../../../../tests/unit/test_cognitive_core.md)
- [unit.test_cutover](../../../../../tests/unit/test_cutover.md)
- [unit.test_identity_ingestion](../../../../../tests/unit/test_identity_ingestion.md)
- [unit.test_memory_bank_paths](../../../../../tests/unit/test_memory_bank_paths.md)
- [unit.test_migration_spike_sampler](../../../../../tests/unit/test_migration_spike_sampler.md)
- [unit.test_node_config](../../../../../tests/unit/test_node_config.md)
- [unit.test_p5_ab_metacontroller](../../../../../tests/unit/test_p5_ab_metacontroller.md)
- [unit.test_p5_strategy](../../../../../tests/unit/test_p5_strategy.md)
- [unit.test_phase4_migration](../../../../../tests/unit/test_phase4_migration.md)
- [unit.test_schema_gate](../../../../../tests/unit/test_schema_gate.md)
- [unit.test_schema_network](../../../../../tests/unit/test_schema_network.md)

## 8. 分析检查清单

- 先确认调用方、入口和失败路径，再看实现细节。
- 改动 API/工具/表结构时同步检查本页“契约事实”和测试映射。
- 任何记忆写入/检索改动都必须用临时 Bank 验证，不能污染真实记忆。
- 涉及 DSH 或桌宠桥接时，继续查 `knowledge/books/07-DSH适配与桌宠链路.md`。

## 9. 源码定位

直接打开 [`legacy/dsh-plugin/service/config/default.yaml`](../../../../../../../legacy/dsh-plugin/service/config/default.yaml)。本页由 `knowledge/library/build.py` 生成；修改源码后重新运行生成器即可更新。
