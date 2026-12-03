# AT61：求解适配与独立验证

2026-11-28，本轮已经接入并运行真实求解模型，完成原始预测封存、独立评分、训练来源复核与独立算法对照。**能力门槛未通过**，不能把 AT61 或 R4 标为完成。正式矩阵的 AT61 保持 `blocked`，实现剖面为 `operationalized_with_limits`，表示适配与评测可运行；`capability_gate_passed=false`，生产准入仍为 false。

## 模型选择与可用性

本地 `Qwen/Qwen3-VL-2B-Instruct`，固定 revision `89644892e4d85e24eaac8bacfd4f463576704203`，权重 SHA-256 `7de1838c87a5349b016c26a1c3f7d2bc400a3d485f95ef39a7059ffd734977a0`。模型实际载入 RTX 4060 Laptop 8 GB，支持本次多图时序输入和文本网格任务。[官方模型卡](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct)、[官方推理示例](https://github.com/QwenLM/Qwen3-VL#quickstart)是选择与适配依据；模型卡性能不是本轮通过证据。

其他已配置云端路径没有被当作成功：ModelScope 的配置模型无 provider、备用模型要求账户验证，OpenRouter 无余额。补查 GitCode 后，`models` 列出了 Qwen2.5-VL-72B，但真实推理响应的 HTTP 200 内容是上游 404 / 模型不可用。`gitcode-smoke.json` 保留了这次失败；不能仅根据 HTTP 状态或模型列表报告模型可用。

## 实验如何保持可审阅

- 在任何正式预测前，固定模型、提示词、生成器、输入图、题目、答案哈希及判定门槛。输入与答案分文件保存，模型适配器拒绝包含 `expected` 等额外字段的请求。
- 新任务由检查点固定后采样的随机源生成：12 条新物体守恒、12 条同事件亮度/尺寸变换、8 条组合抽象。物理任务为明确标记的合成二维封闭托盘，不冒充实拍、三维物理或人类发育实验。变换与原场景相关，统计单位另记为 6 个物体场景组。
- 4 条 Physical Concepts 视频与 3 道公开 ARC 题只作探索性诊断，训练成员关系未知。few-shot 示例是显式测试时上下文，测试答案不会传入模型。
- 正式语义作答每题一次，原文保存在 `predictions.jsonl`，先记录封存 SHA-256，再由另一个进程读取答案精确评分。评分不是模型自评。
- 本地试验门槛预先设为每族至少 75% 精确正确、至少比常量/原样复制基线高 10 个百分点、配对变换一致性至少 90%，且所有题均有结构化预测。这是有限工程试验门槛，不是生产 SLA 或科学认证标准。

## 实测结果

- 新物体守恒 **6/12（50%）**，常量基线 50%，未通过。
- 亮度/尺寸变换 **6/12（50%）**，基线 50%，未通过。
- 组合抽象 **0/8**，未通过。
- 公开物理视频 **2/4**；公开 ARC **0/3**，其中两条资源失败，另一条预测错误。公开题不纳入训练排除声明。
- 配对变换一致性 **100%**。但模型对这些守恒题均答 conserved，正确率只有 50%；因此一致性不能单独证明理解了不变性。

独立工具对照使用连通区域计数和从示例拟合的有限程序搜索，不调用 Qwen、不读取测试答案生成预测。它解出 24/24 个二维托盘视图和 7/8 个组合网格；对三维物理及所测公开 ARC 题明确弃答。该对照没有学习权重，限定为二维托盘、六种几何变换和一致颜色映射，不能称作通用物理/抽象模型。

另一个组合题的训练示例未包含测试所需颜色 4，因此对照正确地返回无法确定映射。主结果保留原先 0/8，不事后删题；即便把这道歧义题单列，模型在其余七题上仍为 0/7，未改变不通过结论。后续全新评测应在生成时检查示例颜色覆盖，不能在原题上补示例后仍宣称独立盲测。

## 资源中断与修订

第 33 条公开长网格题导致 8 GB GPU 显存压力，第一段进程被中断。已完成的 32 条结果保持原样；中断题明确记为失败，未重新求答案。修订只添加 4096 输入 token 上限、80% CUDA 分配上限及题间缓存清理；模型、提示词、输入、答案和门槛均未改变。另一条超输入预算的公开题也记为失败。

原 `plan.json` 没有改写。`runtime-amendment.json` 分别绑定原代码与资源修订后的代码哈希。`frozen-source/` 是运行后逆向重建、逐字节哈希匹配原计划的源码副本，不冒称运行前已保存的快照。当前适配器可在预算内复跑；原输出不能覆盖或作为新的语义尝试重跑。

## 训练排除能证明到哪里

独立来源审查见 [AT61_TRAINING_EXCLUSION_REVIEW.md](AT61_TRAINING_EXCLUSION_REVIEW.md)。本地元数据记载该固定权重仓库修订时间在 2025 年，随后于 2026-11-28 固定权重并生成新实例。可作有限的“检查点后新生成实例来源”声明；未做上游全语料匹配，不能声称所有实例绝对未重合。

公开 ARC / Physical Concepts 是否进入预训练、后训练、视觉编码器或蒸馏教师数据仍为 **unknown**；规则、模板、概念训练排除也未证实。模型发布日期不是语料截止日期；nonce 为 256 bit 也不等于每题具有 256 bit 有效熵。[官方技术报告](https://arxiv.org/html/2511.21631v2)披露的是多来源训练过程，不能替代对这两套数据的逐样本排除证明。

## 代码与复跑

代码入口：`service/src/cognitive_memory/grounding/solver.py`。只有实例化 `LocalQwenSolver` 才加载可选 Torch/Transformers 依赖；`local_files_only=True`、不执行远程模型代码，不访问 Bank，也未增加生产自动感知行为。

从桌宠根目录运行：

```powershell
# 需要模型文件及 plan.json 已存在；已封存预测不可覆盖。
python dsh-mnemosyne/scripts/at61_experiment.py evaluate --workspace .
python dsh-mnemosyne/scripts/at61_independent_check.py --workspace .
python dsh-mnemosyne/scripts/summarize_real_dependencies.py --workspace .
```

`prepare` 只允许未冻结的新输出目录；`infer` 拒绝覆盖已封存结果。若要再次做能力验收，须为新试验明确建立新输出目录/协议，不能删除封存文件来重抽题或挑选好成绩。

本轮 GPU 评测环境是专用 venv，继承既有 CUDA Torch 2.11.0，隔离安装 Transformers 4.57.3、Tokenizers 0.22.1、Torchvision 0.26.0+cu128，以及与 numpy ABI 兼容的 pandas/scikit-learn。原全局环境未修改。该叠加环境不是 W11 的干净发布安装证明。

回执位于桌宠根 `reports/reconstruction/20261128-at61/`：`plan.json`、`evaluation.json`、`predictions.seal.json`、`independent-oracle-check.json`、`runtime-amendment.json`、`checkpoint-metadata.json`。原始预测和训练排除未知项都保留。本轮没有部署、重启正式进程或写正式 Bank，版本保持 2.0.0。
