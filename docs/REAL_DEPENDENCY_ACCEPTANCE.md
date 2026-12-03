# 真实依赖验收：AT27/29/32/55/57/59/60/61

2026-11-28，本批只运行隔离脚本、临时 Bank 和本地模型。产品版本仍为 2.0.0；没有替换正式 wheel、重启服务、迁移或写入正式 Bank。`ready_for_production=false`。

AT61 后续求解适配与独立验证已运行，能力门槛未通过；正式验收仍 `blocked`，实现剖面为 `operationalized_with_limits`。以下原批次材料记录保留历史上下文，最新结论见 [AT61_SOLVER_ACCEPTANCE.md](AT61_SOLVER_ACCEPTANCE.md)。不能把适配可运行解读为 AT61 或 R4 验收完成。

## 已有回执与限制

- AT27：真实工作区截图由 RapidOCR 1.4.4 提取 65 个文本区域。Observation 保留像素多边形、源图哈希和 ONNX 权重哈希；未知事件时间、Bank、Scope 保持 null。截图中的“演示数据·API 未接入”是可见文本，不是正式 Bank 状态的证据。
- AT29：固定版本 CLIP 对水果、狒狒两个场景及亮度/尺寸派生视图正确分类 4/4。同源变换与独立场景分开记录；这不是大规模聚类评测。
- AT32：真实 HTTP 获取 Middlebury 原始文档；有授权但没有 provider 时感知不得报告已经联网。视频帧的视觉比较挑战“厨房”先验，双方假设及独立候选 Relation 都保留；仍是模型推断。亮度/尺寸变换只覆盖两个照片场景。
- AT55：OpenCV 真实视频按 10 fps 解码第 0/20/40 帧，语言步骤绑定 0/2/4 秒。CLIP 双编码、视觉单模态、语言单模态在同题上的粗粒度保持分数均为 1.0。语言描述与语义答案重叠，属于明确记录的上限对照；没有证明双编码优势、动作学习或广泛迁移。
- AT57：本机 Python 子进程实际复制文件，独立重算输出哈希；可信宿主 resolver 按收据 ID、任务、操作和结果核验，隔离 HTTP 调用返回成功。没有正式 DSH 插件端到端回执，也没有据此声称学会模仿动作。
- AT59：本地 `openai/clip-vit-base-patch32`，revision `3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`，512 维真实图文向量，包含原始对照、依赖版本和权重哈希。hash 只是完整性/基线，不是语义模型。
- AT60：Middlebury Adirondack 的双目图、标定与视差真值，基线单位毫米。StereoSGBM 预测后在预定网格采样：3600 点中 2966 点有效（82.39%），3D RMSE 1252.893 mm。没有应用精度阈值，故只证明测量链可运行；不声称精度合格，也没有标定用户设备。筛除无效视差，不按残差挑好点。
- AT61：仍 blocked。已下载 Physical Concepts 客体持续性 probe 首个 shard，解码 4 段 15 帧视频；下载 3 道 ARC evaluation 任务并另存不含测试答案的输入文件。还缺时序物理/抽象求解模型适配、独立预测、组合任务覆盖与模型训练排除证据。公开 evaluation 标签不能证明基础模型未见过任务。

权威矩阵仍在桌宠仓库 `docs/reconstruction/mnemosyne-grok47-2026-11-27/data/acceptance-cases.json`；七条改为有范围限制的 `isolated_verified`，AT61 保持 `blocked`。63/8/1 是隔离/正式/阻塞条数，不是生产准入结论。

## 复跑

从桌宠仓库运行，下列路径中的 `dsh-mnemosyne` 为兼容入口。输出位于 `reports/reconstruction/20261128-real-dependencies`。

本轮使用系统 Python 3.10 的依赖，并在专用 `venv --system-site-packages` 中覆盖 pandas 2.3.3、scikit-learn 1.7.2，避免原环境 numpy ABI 冲突。这个评测环境不是干净发布环境，也不替代 W11 的发布依赖锁。

```powershell
python dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only materials
python dsh-mnemosyne/scripts/collect_heldout_materials.py --workspace .

$evalPython = 'reports/reconstruction/20261128-real-dependencies/venv/Scripts/python.exe'
& $evalPython dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only clip
& $evalPython dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only ocr
& $evalPython dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only demonstration
python dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only network
python dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only host
python dsh-mnemosyne/scripts/run_real_dependency_acceptance.py --workspace . --only calibration
python dsh-mnemosyne/scripts/summarize_real_dependencies.py --workspace .
```

CLIP 权重放在上述输出目录的 `model` 下，可用 huggingface_hub 按固定 revision 下载 `*.json`、`merges.txt`、`vocab.json`、`pytorch_model.bin`。加载时 `local_files_only=True`，不执行远程模型代码。

`--only vision` 会读取已有 ModelScope 配置，仅在内存使用密钥。配置的 Qwen3-VL 返回 400（无 provider），评测用 Qwen3.5 返回 403（账号需邮箱验证）；另行探测的 OpenRouter 返回 402（无余额）。这些失败没有记作成功，也没有修改配置、充值或账户设置。实际成功的本轮链路使用本地 OCR/CLIP。回执中的云端部署 revision 未披露，保持 null。

## 宿主契约变化

`prepare_reproduction` 只能使用调用者之外安装的 `receipt_resolver`。HTTP 使用 `app.state.demonstration_receipt_resolver`；未配置时继续返回 503。请求不能安装 resolver，JSON/string 收据不能单独声明执行成功。resolver 应从可信宿主执行日志查询，并验证目标结果，再返回 `receipt_id/operation/task_id/result_ref/result_sha256/exit_code/verified_result`。Node 工具转发 `task_id`，与服务端绑定字段一致。此入口核验已经发生的动作，不负责执行任意命令。

物理标定由配对参考点和估计点计算 RMSE，忽略调用方自报的 `error`。守恒评测比较实际 `prediction/expected`，拒绝 `held=true`、重复题 ID、训练集行、缺失预测和缺失任务族。所有测量均不自动晋升 Knowledge。

## 来源和再分发

- [CLIP 模型卡](https://huggingface.co/openai/clip-vit-base-patch32)：模型局限及版本。
- [OpenCV 样本](https://github.com/opencv/opencv/tree/4.11.0/samples/data)：照片与真实视频；保留原始文件来源，不把派生帧计为独立视频。
- [Middlebury 原始说明](https://vision.middlebury.edu/stereo/data/scenes2014/)：相机、毫米基线及深度换算。下载仅用于本地评测；再分发前核对原站条款与引用要求。
- [Physical Concepts](https://github.com/google-deepmind/physical_concepts)：数据 CC-BY-4.0，署名 Piloto、Weinstein、Battaglia、Botvinick / DeepMind；代码 Apache-2.0。
- [ARC-AGI](https://github.com/fchollet/ARC-AGI)：保留 evaluation 划分，Apache-2.0。测试答案只用于评分，未来模型请求使用 `arc-input-*` 文件。

## 检查

Python 相关回归 38 passed。Node `src/test/*.mjs` 43 passed、1 skipped（真实 rc.5 冷启动）；该跳过项没有改为通过。源码、测试与回执未部署到正式进程。
