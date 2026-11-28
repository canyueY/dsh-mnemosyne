# T2 · 嵌入 Provider 脚手架验收记录

状态：本地 `BAAI/bge-small-zh-v1.5` 已接入，隔离回填与 A/B 达到方案指标。等待 M2 确认。默认 Provider 仍是哈希，正式 Bank 不参与本轮验收。

## 接口与兼容

- `EmbeddingProvider` 区分 `embed_query` 和 `embed_document`，声明 `dim`、`model_id` 与 `version`。`HashNgramEmbedding` 使用原 512 维哈希算法，身份为 `hash-ngram` / `1`。
- 复用现有按名称注册和 OpenAI 兼容适配器。未配置时走离线哈希；`DSH_MEMORY_EMBEDDING_PROVIDER=hash-ngram` 可显式选用哈希，忽略已注册的 Provider 和端点配置。HTTP 适配器继续从环境读取端点、模型和密钥，可用 `DSH_MEMORY_EMBEDDING_VERSION` 标注模型版本。实际版本仍需由选定模型和宿主配置保证。
- 旧的单方法 `embed` Provider 仍可运行。未声明版本的旧适配器标记为 `unversioned`，此身份不能用于后续持久化回填验收。
- 融合与辅助重排在各自的向量比较中校验模型身份、维数和数值。Provider 失败或在本次向量比较期间更换身份时，该路从哈希重算，不保留局部外部向量结果。回执只保留受控错误码。默认哈希的检索结果结构保持原样。显式 Provider 的模型和版本会出现在相应检索回执。

## 已验证

- T1 离线基线与本轮候选逐题对比：158 条的状态、Top-5 ID 顺序、候选分数、命中判定、汇总和分组指标完全一致。报告的差异只有服务源码指纹。Recall@5 为 88.97%，MRR@5 为 0.8348，两类对抗指标均为 10/10。
- 专项回归共 29 项通过。覆盖原始哈希值、查询/文档接口区分、同维度版本不匹配、通道回退、非有限输入及错误回执。另在临时 Bank 使用测试替身验证了 `run_retrieve` 的融合条目与辅助通道标注。
- 服务全量回归 589 项通过。插件回归 48 项通过、1 项跳过（真实 rc.5 宿主冷启动），`npm run check` 通过。

## D1 模型与执行口径

固定 [BAAI 发布修订](https://huggingface.co/BAAI/bge-small-zh-v1.5/tree/7999e1d3359715c523056ef9478215996d62a620) `7999e1d3359715c523056ef9478215996d62a620`。Provider 检查权重和五个配置/分词文件的 SHA-256，以本地 Safetensors 在 CPU 上编码。输入最多 512 tokens，按模型卡用 CLS 池化和 L2 归一化，检索指令只加到查询。模型仅在显式启用时加载，默认发行包不用安装模型推理依赖。

已备好模型文件和 Python 运行环境时，可用 `DSH_MEMORY_EMBEDDING_PROVIDER=bge-small-zh-v1.5` 及 `DSH_MEMORY_EMBEDDING_LOCAL_DIR=<本地快照目录>` 启用。桌宠和 DSH 启动桥均已继承调用环境。以下是隔离验收入口，运行使用 Python 3.10、PyTorch 2.9.1、Transformers 4.57.3 和 Safetensors 0.8.0。

```powershell
python -B engineering/mnemosyne-retrieval-benchmark-v1/run_bge_evaluation.py --model-dir <本地快照目录> --output <新报告路径>
```

回填脚本接受走已有导出授权生成的 Interchange JSONL，逐条提交到专用副库，并用导出哈希、模型身份及维度拦截跨版本续跑。相同文档文本在一个快照中复用一条向量，副库保留 Bank 和记忆 ID 映射。本轮副库是可审计的回填工件，在线排序仍在词法候选上即时编码；该路径的指标不代表全库向量召回。

```powershell
python -m cognitive_memory.retrieval.embedding_backfill --source <授权导出.jsonl> --output <新库.mnemo-vectors.sqlite3> --model-dir <本地快照目录> --max-new 17
python -m cognitive_memory.retrieval.embedding_backfill --source <授权导出.jsonl> --output <同一副库.mnemo-vectors.sqlite3> --model-dir <同一快照目录> --verify 50
```

## 本地模型验收结果

| 指标 | 哈希 | BGE |
| --- | ---: | ---: |
| Recall@5 | 88.97% | 88.97% |
| MRR@5 | 0.8348 | 0.8407 |
| 旧事实误召回 | 10/10 | 10/10 |
| 未存信息返回候选 | 10/10 | 10/10 |

158 条中 2 条改善、156 条持平、0 条退步，按每题的期望召回、排名和适用的对抗判定统计。错字偏好题 `fact_user_preference-noise` 的首个正确结果从第 5 升到第 3，外部导入口语题 `external_import-colloquial` 从第 3 升到第 1。现有权重、阈值和语料标签保持原样。未存信息指标仍是检索代理指标，未测下游回答或拒答。

回填使用临时 Bank 的 50 条授权合成记录。第一次提交 17 条，重新打开副库后补足 33 条；最终 45 条不同文本对应 45 份 512 维向量。逐条重新编码并比较浮点存储字节，50/50 一致，临时源 Bank 的 SHA-256 前后一致。现有检索出口每次最多导出 50 条，覆盖范围限于本次隔离快照。

[逐题 A/B 与回填回执](bge-evaluation.json) SHA-256 为 `9cc621cd46a5c16282ded00d11dac749ce62f9eed773123d86f5c9aa361d95f1`。第二次运行独立重建临时库，逐题候选、分数、分组汇总和判定一致。

最终回归：Node 服务全量 596 项通过，评分器 3 项通过，桌宠桥接与客户端 25 项通过。插件 48 项通过、真实 rc.5 冷启动 1 项跳过；`npm run check` 通过。
