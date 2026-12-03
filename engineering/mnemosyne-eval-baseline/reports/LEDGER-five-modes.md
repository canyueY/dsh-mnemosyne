# "第一阶段还差 2/5" 账本对账（2026-11-27）

## 1. 声称溯源

- 字面 "2/5" 在仓库全部 md/json 中**无出处**（grep 核验：engineering、reports、
  docs/audits、docs/reconstruction 均无匹配）。它只出现在用户转述中。
- 最接近的书面依据：`docs/reconstruction/mnemosyne-grok47-2026-11-27/sources/Muse_稿件与项目代沟分析.md`
  对稿件五模式的逐项判定，其中恰有 **2 项"真缺失"**：模式二（格式塔）与模式四（场景校准）。
  "还差 2/5" 大概率是这个计数的转述。
- 该分析的性质必须记住：**静态阅读、未运行**，对照的是旧 commit a0478d0（main），
  不是当前工作树。按根 AGENTS.md，它只能算 Claim 候选，不能当已完成的事实账本。

## 2. 逐模式对账（当前代码证据，2026-11-27）

当前树：feat/shallow-memory-lifecycle（dirty，含 Grok W03 批与 Qoder F3/阶段 A）。
证据方式：文件存在 + 关键行 grep + 既有测试回执；不是完整能力审计。

| 模式 | 稿件要求 | Muse 判定（a0478d0） | 当前代码证据 | 对账结论 |
|---|---|---|---|---|
| 一 · 获取转码 | 文本/截屏转码、过滤入第一层 | 形态对齐、目的相反（留证降级） | `ingestion/pipeline.py` 存在；`coerce_long_term_status` 在 core/service.py 与 ingestion 执法 | **存在（变形）**，判定不变 |
| 二 · 格式塔 | 临近/相似/连续/闭合，空白补齐 | 真缺失 + 主动拒绝 | `cognition/schema_discovery.py` 仍是词元 Jaccard≥0.22 贪心聚类（:64/:77/:121），只产 PROPOSED；无 perception/ 模块；闭合/连续仍被制度性禁止（consolidate 标 lossy） | **仍真缺失**，归 W04/W07；"补空白"属哲学红线，不是待办 bug |
| 三 · 匹配实例化 | 命中即定性、瞬间调背景 | 变形（候选—证据—验证慢流程） | `claims/store.py`、`verification/assessment.py`、TMS 存在；晋升证据门 13/13 契约通过（本题库） | **存在（变形）**，判定不变 |
| 四 · 场景校准 | 厨房权重、跨域抑制、互联网直搜、恒常性 | 真缺失（当时无场景先验） | **已变化**：`retrieval/scene.py` 落地（Grok W03，kitchen-v1 权重 + alignment 抑制，mixed 内容标 ambiguous/0.0）；kitchen 矩阵有实际断言，但 K1 仅**部分验收**（AT23/AT25 partial，K2/K3 未开始）；互联网直搜与恒常性校验仍无 | **部分落地，未闭合**；不再能称"真缺失"，也不能称"完成" |
| 五 · 输出回炉 | Patch 自动回炉重跑 | 变形（受控手术） | `cognition/change_plan.py`、reevaluate、fault/rollback 存在；`BACKGROUND_CONSOLIDATION_ENABLED=False` 仍默认关（consolidate.py:21），开启需 E11 确认+影子运行 | **存在（变形）**，判定不变；巩固开关是治理决定不是缺口 |

另注：补三（贝叶斯预测误差）在 Muse 分析中是"核心缺失"，对应 W05；
`prediction/` 模块不存在，`autonomy/store.py` 的 attention_items（priority/aging）
只是可复用底座。**它不在"五模式"计数内**，不要混进 2/5。

## 3. 对账结论

1. "还差 2/5" 作为今天的规划事实**已过时**：两个"真缺失"里，模式四已被 W03
   部分补上（K1 未闭合），模式二仍缺失。当前诚实表述是：
   **五模式中 1 项真缺失（模式二）+ 1 项部分落地未闭合（模式四）+ 3 项存在但变形**。
2. "变形"与"主动拒绝"不是欠账：留证降级、慢流程验证、拒绝自动补空白是立项红线
   （根 AGENTS.md / Muse 分析第 10/14 条同类），对账时保留哲学区分，不折算成失败项。
3. 该账本只 reconciles 声称与代码存在性；模式四的**质量**结论以 Grok 的 K1/K2/K3
   回执为准（当前 K1 部分验收），本账本不替代验收。
4. 在用户确认 "2/5" 的实际所指之前，W05 预测层规划引用本账本，不引用 "2/5" 原话。

## 4. 后续动作

- 模式四闭合：等 Grok K1-A/K1-B → K2 → K3 回执（见分工对齐文档）。
- 模式二：W04 五模式 Perception 任务书已定义范围；启动前需真实材料 run 与
  转换不变性测试，mock 只报模拟状态。
- 巩固回路（模式五的自动化侧）：E11 已确认、F3 前置已清除；影子运行待启动。
- W05 预测：先登记后观察、Brier/校准集、未校准 shadow——按任务书，不因本账本提前。